"""Cinematic reel: written lines -> emotional voice -> parallel shots -> scored, graded MP4.

    python services/render-agent/reel.py examples/cinematic/blink.json out/blink --footage procedural
    python services/render-agent/reel.py my-reel.json out/mine --footage mpt   # MoneyPrinterTurbo stock

Never publishes. See docs/cinematic.md.
"""
import argparse
import hashlib
import json
import math
import multiprocessing
import os
import secrets
import subprocess as sp
import sys
import tempfile
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor, as_completed
from pathlib import Path

import numpy as np
import soundfile as sf
from PIL import Image, ImageDraw

from cine import captions, grade, motion, quality, sound, voice
from film import ROOT, backdrop, planet, stamp, validate
from providers import (comfy_media, comfy_upload, moneyprinter_clip, mpt_settings, setting_int, take_quota,
                       workflow_bytes)

FPS = 30
SPF = voice.RATE // FPS  # audio samples per video frame
IMAGES, VIDEOS = (".jpg", ".jpeg", ".png"), (".mp4", ".mov")
MOVES = ("push", "left", "pull", "right", "rise")
STORYBOARD_MOVES = {"Push in": "push", "Pull back": "pull", "Pan left": "left",
                    "Pan right": "right", "Locked": "push"}


def language(plan):
    """Devanagari lines get Hindi speech unless the plan says otherwise."""
    if plan.get("lang"):
        return plan["lang"]
    return "hi" if any("\u0900" <= c <= "\u097f" for s in plan["scenes"] for c in s["text"]) else "en-us"


def narrate(plan, synth):
    """Speak every scene and lay it on an exact 30 fps timeline."""
    scenes, audio, frame = [], [], 0
    total = len(plan["scenes"])
    for i, scene in enumerate(plan["scenes"]):
        x, words, reveal = voice.speak(scene, i, total, synth, plan.get("speed", 1.0))
        tail = 1.0 if i == total - 1 else 0.22
        frames = math.ceil((len(x) + tail * voice.RATE) / SPF)
        audio.append(np.pad(x, (0, frames * SPF - len(x))))
        move = scene.get("move") or STORYBOARD_MOVES.get(scene.get("motion")) or MOVES[i % len(MOVES)]
        scenes.append(dict(start=frame / FPS, frames=frames, words=words, reveal=reveal, move=move))
        frame += frames
    return np.concatenate(audio), scenes


def procedural(index, folder):
    """Original space plates. Only used when asked for, never as a silent fallback."""
    path = folder / f"plate-{index}.png"
    styles = ("Cinematic documentary", "Dark mystery", "Modern technology explainer", "Animated storytelling")
    im = backdrop(31 + index, styles[index % len(styles)]).resize((1296, 2304), Image.Resampling.BICUBIC)
    size = (1500, 900, 620, 1100)[index % 4]
    ball = planet(index).resize((size, size), Image.Resampling.LANCZOS)
    centre = ((1000, 1900), (300, 700), (650, 1000), (900, 450))[index % 4]
    im.paste(ball, (centre[0] - size // 2, centre[1] - size // 2), ball)
    im.save(path)
    return path


def stock(plan, scene, seconds, cache, take=0, fresh=False):
    """One MoneyPrinterTurbo job per scene, so the footage follows the line. Cached and quota-bounded."""
    settings = mpt_settings()
    terms = [t.strip() for t in scene.get("stockTerms", scene.get("terms", "")).split(",") if t.strip()][:5]
    terms = terms or [scene.get("label") or plan.get("title", "cinematic")]
    terms = terms[take % len(terms):] + terms[: take % len(terms)]  # a retake leads with the next term
    text = scene["text"].replace("|", " ")
    clip = max(3, min(10, math.ceil(seconds)))
    key = hashlib.sha256(json.dumps(["reel-v1", settings, text, terms, clip, take]).encode()).hexdigest()
    path = cache / f"{key}.mp4"
    if fresh or not path.exists():
        take_quota(cache, "moneyprinterturbo")
        part = path.with_suffix(".part")
        part.write_bytes(moneyprinter_clip(settings, text, terms, clip))
        os.replace(part, path)
    return path


def generated(plan, index, seconds, base, cache, fresh=False):
    """One ComfyUI shot. With a reference image it is image-to-video, so a character keeps one face."""
    scene = plan["scenes"][index]
    name = scene.get("character")
    person = plan.get("characters", {}).get(name, {}) if name else {}
    if name and not person.get("image"):
        raise ValueError(f"Scene {index + 1}: add characters.{name}.image")
    reference = scene.get("image") or person.get("image")
    if reference:
        reference = (base / reference).resolve()
        if not reference.is_file() or reference.suffix.lower() not in IMAGES:
            raise ValueError(f"Scene {index + 1}: reference must be an existing PNG or JPG")
    workflow = workflow_bytes("AI video", "RF_COMFY_I2V_WORKFLOW" if reference else None)
    if reference and b"{{IMAGE}}" not in workflow:
        raise ValueError("RF_COMFY_I2V_WORKFLOW needs an {{IMAGE}} placeholder in its LoadImage node")
    action = scene.get("action") or scene["text"].replace("|", " ")
    prompt = ". ".join(x for x in (action, person.get("look"), plan.get("continuity"),
                                   "vertical cinematic shot, no text or captions") if x)[:2048]
    seed = int(hashlib.sha256(f"{plan.get('seed', 7)}:{name or index}".encode()).hexdigest()[:8], 16)
    length = max(2, min(setting_int("RF_COMFY_SECONDS", 5, 2, 16), math.ceil(seconds)))
    digest = hashlib.sha256(json.dumps([prompt, seed, length]).encode() + workflow)
    if reference:
        digest.update(reference.read_bytes())
    path = cache / f"gen-{digest.hexdigest()}.mp4"
    if fresh or not path.exists():
        take_quota(cache, "comfyui")
        image = comfy_upload(reference) if reference else None
        part = path.with_suffix(".part")
        part.write_bytes(comfy_media(prompt, secrets.randbits(32) if fresh else seed, "AI video",
                                     workflow, length, image))
        os.replace(part, path)
    return path


def review(plan, paths, timeline, cache):
    """Check stock clips in story order. One retake per weak or repeated shot, then keep it and say so."""
    seen, warnings = [], []
    for i, path in enumerate(paths):
        if plan["scenes"][i].get("media"):
            continue
        for attempt in (0, 1):
            reasons, hashes = quality.inspect(path)
            if any(quality.repeats(hashes, earlier) for earlier in seen):
                reasons.append("repeats an earlier shot")
            if not reasons or attempt:
                break
            path = stock(plan, plan["scenes"][i], timeline[i]["frames"] / FPS, cache, take=1)
        if reasons:
            warnings.append(f"Scene {i + 1}: {', '.join(reasons)}")
        paths[i] = path
        seen.append(hashes)
    return warnings


def footage(mode, plan, index, seconds, base, cache, fresh=False):
    scene = plan["scenes"][index]
    if scene.get("media"):
        path = (base / scene["media"]).resolve()
        if not path.is_file() or path.suffix.lower() not in IMAGES + VIDEOS:
            raise ValueError(f"Scene {index + 1}: media must be an existing image or MP4/MOV")
        return path
    if mode == "comfy":
        return generated(plan, index, seconds, base, cache, fresh)
    if scene.get("character"):
        raise ValueError(f"Scene {index + 1}: characters need --footage comfy, or give the scene its own media")
    if mode == "mpt":
        return stock(plan, scene, seconds, cache, fresh=fresh)
    if mode == "procedural":
        return procedural(index, cache)
    raise ValueError(f"Scene {index + 1} has no media; add it or pass --footage mpt|comfy|procedural")


def sources(path, count, width, height):
    """Yield one source picture per output frame. Stock loops; generated acting holds its last frame."""
    big = (width * 6 // 5, height * 6 // 5)
    if path.suffix.lower() in IMAGES:
        with Image.open(path) as im:
            scale = max(big[0] / im.width, big[1] / im.height)
            still = im.convert("RGB").resize((math.ceil(im.width * scale), math.ceil(im.height * scale)),
                                             Image.Resampling.LANCZOS)
        left, top = (still.width - big[0]) // 2, (still.height - big[1]) // 2
        still = still.crop((left, top, left + big[0], top + big[1]))
        for _ in range(count):
            yield still
        return
    graph = f"fps={FPS},scale={big[0]}:{big[1]}:force_original_aspect_ratio=increase,crop={big[0]}:{big[1]}"
    loop = ["-stream_loop", "-1"]
    if path.name.startswith("gen-"):  # a repeated head turn looks wrong
        loop, graph = [], graph + ",tpad=stop_mode=clone:stop_duration=60"
    cmd = ["ffmpeg", "-nostdin", "-v", "error", "-protocol_whitelist", "file", *loop,
           "-f", "mov", "-enable_drefs", "0", "-i", str(path), "-an", "-vf", graph,
           "-frames:v", str(count), "-pix_fmt", "rgb24", "-f", "rawvideo", "-"]
    with sp.Popen(cmd, stdout=sp.PIPE) as proc:
        try:
            for _ in range(count):
                raw = proc.stdout.read(big[0] * big[1] * 3)
                if len(raw) != big[0] * big[1] * 3:
                    raise ValueError(f"Cannot decode {path.name}")
                yield Image.frombytes("RGB", big, raw)
        finally:
            proc.stdout.close()
            proc.kill()


def render_shot(job):
    """Runs in a worker process. Independent of every other shot."""
    index, scene, media, look, width, seed, out = job
    height = width * 16 // 9
    seconds = scene["frames"] / FPS
    hit = None if scene["reveal"] is None else scene["reveal"]
    camera = motion.Camera(scene["move"], seconds, seed + index, hit=hit)
    dust = motion.Dust(seed + index)
    track = captions.Track(captions.chunks(scene["words"]))
    rng = np.random.default_rng(seed + index)
    part = out.with_suffix(".part.mp4")
    encoder = sp.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24",
                        "-s", f"{width}x{height}", "-r", str(FPS), "-i", "-", "-an", "-c:v", "libx264",
                        "-preset", "veryfast", "-crf", "20", "-maxrate", "9M", "-bufsize", "18M",
                        "-pix_fmt", "yuv420p", "-threads", "2",
                        str(part)], stdin=sp.PIPE)
    try:
        for i, source in enumerate(sources(media, scene["frames"], width, height)):
            t = i / FPS
            im = camera.frame(source, t, width, height)
            dust.draw(ImageDraw.Draw(im, "RGBA"), t, width, height)
            flash = 0.0
            if hit is not None and t >= hit:
                flash = 0.55 * math.exp(-14 * (t - hit))
            elif index and i < 5:
                flash = 0.22 * (1 - i / 5)
            im = grade.finish(im, look, rng, grain=2.0 * width / 1080, flash=flash)
            encoder.stdin.write(track.draw(im, t).tobytes())
    finally:
        encoder.stdin.close()
        code = encoder.wait()
    if code:
        raise ValueError(f"Encoding failed for shot {index + 1}")
    os.replace(part, out)
    return out


def shot_path(job, cache):
    """Content address: identical inputs reuse the rendered shot."""
    index, scene, media, look, width, seed, _ = job
    digest = hashlib.sha256()
    for source in [media, *sorted((Path(__file__).parent / "cine").glob("*.py")), Path(__file__)]:
        with open(source, "rb") as f:
            digest.update(hashlib.file_digest(f, "sha256").digest())
    digest.update(json.dumps([index, scene, look, width, seed]).encode())
    return cache / f"shot-{digest.hexdigest()}.mp4"


def render_project(plan, out, mode, preview=False, workers=None, base=ROOT, synth=None, progress=print, redo=()):
    scenes = plan.get("scenes") or []
    if not 1 <= len(scenes) <= 16 or not all(0 < len(s.get("text", "").strip()) <= 320 for s in scenes):
        raise ValueError("Supply 1-16 scenes of 1-320 characters each")
    look = plan.get("look", "teal_orange")
    grade.lut(look)  # fail before the slow work
    out = Path(out).resolve()
    out.mkdir(parents=True, exist_ok=True)
    cache = Path(os.getenv("RF_MEDIA_CACHE", str(ROOT / "out" / "media-cache"))).resolve()
    cache.mkdir(parents=True, exist_ok=True, mode=0o700)
    width = 540 if preview else 1080
    seed = int(plan.get("seed", 7))
    lang = language(plan)
    unknown = {s["ambience"] for s in scenes if s.get("ambience")} - set(sound.AMBIENCE)
    if unknown:
        raise ValueError(f"Unknown ambience {sorted(unknown)}; choose from {sorted(sound.AMBIENCE)}")
    progress("Narration")
    synth = synth or voice.kokoro_synth(plan.get("speaker", "hm_omega" if lang == "hi" else "am_michael"), lang)
    speech, timeline = narrate(plan, synth)
    cuts = [s["start"] for s in timeline[1:]]
    reveals = [s["start"] + s["reveal"] for s in timeline if s["reveal"] is not None]
    sf.write(out / "voice.wav", speech, voice.RATE)
    ambience = [(line["ambience"], s["start"], s["start"] + s["frames"] / FPS)
                for line, s in zip(scenes, timeline) if line.get("ambience")]
    sf.write(out / "mix.wav", sound.mix(speech, cuts, reveals, seed, ambience), voice.RATE)

    progress("Rendering")
    workers = max(1, min(workers or os.cpu_count() or 1, len(timeline), 8))
    shots = [None] * len(timeline)
    context = multiprocessing.get_context("spawn")
    with ThreadPoolExecutor(1 if mode == "comfy" else 3) as fetch:  # one GPU job at a time
        paths = list(fetch.map(lambda i: footage(mode, plan, i, timeline[i]["frames"] / FPS, base, cache,
                                                 fresh=i + 1 in redo), range(len(timeline))))
    warnings = []
    if mode == "mpt":
        warnings = review(plan, paths, timeline, cache)
    with ProcessPoolExecutor(workers, mp_context=context) as pool:
        rendering = []
        for i, path in enumerate(paths):
            job = [i, timeline[i], path, look, width, seed, None]
            job[6] = shots[i] = shot_path(job, cache)
            if not shots[i].exists():
                rendering.append(pool.submit(render_shot, job))
        for done in as_completed(rendering):
            done.result()

    words = [(s["start"] + a, s["start"] + b, w, style) for s in timeline for a, b, w, style in s["words"]]
    cues = [f"{stamp(a)} --> {stamp(b)}\n{text}\n" for a, b, text, _ in captions.chunks(words)]
    (out / "film.srt").write_text("\n".join(f"{i + 1}\n" + c.replace(".", ",", 2) for i, c in enumerate(cues)))
    (out / "film.vtt").write_text("WEBVTT\n\n" + "\n".join(cues))
    movie = out / "film.mp4"
    with tempfile.TemporaryDirectory(dir=out) as tmp:
        listing = Path(tmp) / "cuts.txt"
        listing.write_text("".join(f"file '{p.as_posix()}'\n" for p in shots))
        sp.run(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", str(listing),
                "-i", str(out / "mix.wav"), "-map", "0:v", "-map", "1:a", "-c:v", "copy",
                "-af", "loudnorm=I=-15:TP=-2:LRA=9", "-ar", "48000", "-c:a", "aac", "-b:a", "192k",
                "-shortest", "-movflags", "+faststart", str(movie)], check=True, timeout=600)
    progress("Quality Check")
    report = validate(movie)
    report["media"] = [dict(provider=mode, renderer="cinematic", look=look, narration="Kokoro",
                            reveals=[round(t, 2) for t in reveals], warnings=warnings)]
    (out / "film.json").write_text(json.dumps(dict(project=plan, report=report), indent=2, ensure_ascii=False))
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("plan", type=Path)
    parser.add_argument("out", type=Path)
    parser.add_argument("--footage", choices=("local", "mpt", "comfy", "procedural"), default="local")
    parser.add_argument("--preview", action="store_true", help="540x960")
    parser.add_argument("--workers", type=int)
    parser.add_argument("--redo", type=int, action="append", default=[], metavar="SCENE",
                        help="fetch or generate new footage for this scene number; repeatable")
    args = parser.parse_args()
    try:
        plan = json.loads(args.plan.read_text(encoding="utf8"))
        report = render_project(plan, args.out, args.footage, args.preview, args.workers, args.plan.resolve().parent,
                                redo=set(args.redo))
    except (ValueError, OSError, sp.SubprocessError) as exc:
        print("Render stopped:", exc, file=sys.stderr)
        return 1
    print(json.dumps(report, indent=2))
    print("Review:", args.out / "film.mp4")
    return 0 if report["passQA"] else 2


if __name__ == "__main__":
    sys.exit(main())
