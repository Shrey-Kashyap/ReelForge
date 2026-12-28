import os, math, random, json, re, subprocess as sp, tempfile, sys
from functools import lru_cache
from pathlib import Path
import numpy as np
import soundfile as sf
from PIL import Image, ImageDraw, ImageFont, ImageOps
from math import sin, cos, pi

ROOT = Path(__file__).resolve().parents[2]
RATE = 24000


@lru_cache
def engine():
    # Disable optional ONNX Runtime platform telemetry for local narration.
    import onnxruntime
    onnxruntime.disable_telemetry_events()
    from kokoro_onnx import Kokoro

    return Kokoro(
        str(ROOT / "models/kokoro-v1.0.onnx"), str(ROOT / "models/voices-v1.0.bin")
    )


def run(*args):
    return sp.run(args, check=True, capture_output=True, timeout=420)


def stamp(t):
    n = round(t * 1000)
    return f"00:{n // 60000:02}:{n // 1000 % 60:02}.{n % 1000:03}"


def narrate(p, folder):
    audio = []
    start = 0
    cues = []
    captions = []
    for sc in p["scenes"]:
        sentence = sc["text"]
        for a, b in p.get("dictionary", {}).items():
            sentence = sentence.replace(a, b)
            if len(sentence) > 600:
                raise ValueError("Pronunciation expansion too long")
        cinematic = p.get("mediaMode", "Procedural") != "Procedural"
        delivery = sc.get("delivery", "Natural")
        multiplier, extra = {"Natural": (1, 0), "Urgent": (1.12, -.1), "Intimate": (.93, .15),
                             "Reflective": (.88, .20), "Wonder": (.96, .12)}.get(delivery, (1, 0))
        speed = min(1.35, max(.75, p["speed"] * (multiplier if cinematic else 1)))
        pause = max(.15, min(1, p.get("pause", .38) + (extra if cinematic else 0)))
        if cinematic and os.getenv("RF_TTS_PROVIDER", "kokoro") == "openai-compatible":
            from providers import external_speech
            samples, sr = external_speech(sentence, delivery, speed)
        else:
            if cinematic and os.getenv("RF_TTS_PROVIDER", "kokoro") != "kokoro":
                raise ValueError("RF_TTS_PROVIDER must be kokoro or openai-compatible")
            samples, sr = engine().create(sentence, voice=p["voice"], speed=speed,
                lang="en-gb" if p["voice"].startswith("b") else "en-us")
        assert sr == RATE
        if not len(samples) or not np.isfinite(samples).all():
            raise ValueError("Narration returned invalid audio")
        n = len(samples)
        length = math.ceil((n + RATE * pause) / 800)
        audio.append(np.pad(samples, (2400, length * 800 - n - 2400)))
        sc.update(start=start / 30, end=(start + length) / 30, frames=length)
        words = sc["text"].split()
        # Allocate word boundaries along a smoothed energy envelope, snapping to quiet gaps.
        energy = np.sqrt(
            np.mean(np.pad(samples, (0, 240 - n % 240)).reshape(-1, 240) ** 2, axis=1)
        )
        weight = np.cumsum([0] + [len(w) ** 0.65 + int(w[-1] in ",.!?") for w in words])
        boundaries = [0]
        for w in weight[1:-1]:
            t = int(len(energy) * w / weight[-1])
            lo = max(boundaries[-1] + 1, t - 7)
            if lo >= len(energy):
                raise ValueError("Too many words for speech")
            boundaries.append(lo + int(np.argmin(energy[lo : t + 8])))
        boundaries.append(len(energy))
        sc["words"] = [round(start / 30 + 0.1 + t / 100, 3) for t in boundaries]
        chunks = []
        i = 0
        while i < len(words):
            j = i + 1
            while (
                j < len(words)
                and j - i < 4
                and len(" ".join(words[i : j + 1])) <= 22
                and words[j - 1][-1] not in ".?!,"
            ):
                j += 1
            a, b = sc["words"][i], sc["words"][j]
            chunks.append((a, b, i, words[i:j]))
            cues.append(f"{stamp(a)} --> {stamp(b)}\n" + " ".join(words[i:j]) + "\n")
            captions.append(str(len(cues)) + "\n" + cues[-1].replace(".", ",", 2))
            i = j
        sc["chunks"] = chunks
        start += length
        if start > 3600:
            raise ValueError("Short exceeds two minutes")
    sf.write(folder / "voice.wav", np.concatenate(audio), RATE)
    (folder / "film.srt").write_text("\n".join(captions))
    (folder / "film.vtt").write_text("WEBVTT\n\n" + "\n".join(cues))
    return start / 30


styles = {
    "Cinematic documentary": ("Sans-Bold", "#ffb979", 0.38, 1),
    "Dark mystery": ("Serif-Bold", "#ff735f", 0.42, 0.63),
    "Minimal educational": ("Sans-Bold", "#99ffca", 0.33, 0.8),
    "Animated storytelling": ("Sans-Bold", "#ffd354", 0.46, 1.45),
    "Historical illustration": ("Serif-Bold", "#f7ce90", 0.39, 0.5),
    "Modern technology explainer": ("SansMono-Bold", "#50e3ff", 0.41, 1.23),
}


@lru_cache(100)
def font(size, face="Sans-Bold"):
    return ImageFont.truetype("DejaVu" + face + ".ttf", size)


def backdrop(seed, style):
    rng = np.random.default_rng(seed)
    y, x = np.mgrid[:1152, :648].astype("f")
    a = np.zeros_like(x)
    for k in (4, 9, 17, 38, 95, 220):
        a += (
            np.array(
                Image.fromarray(rng.normal(size=(k * 2, k)).astype("f")).resize(
                    (648, 1152), 3
                )
            )
            / k**0.36
        )
    cloud = np.exp(-(((y - 0.94 * x - 125 - 95 * a) / 230) ** 2))
    base = [7, 13, 26]
    color = [
        [44, 81, 105],
        [65, 28, 36],
        [16, 56, 59],
        [94, 54, 120],
        [98, 71, 40],
        [17, 62, 94],
    ][list(styles).index(style)]
    field = np.array(base) + (np.maximum(0, a + 0.85) * cloud)[..., None] * color
    field += rng.normal(0, 2, x.shape)[..., None]
    img = Image.fromarray(np.clip(field, 0, 255).astype("uint8"))
    d = ImageDraw.Draw(img)
    for i in range(1450):
        v = int(rng.integers(48, 244))
        d.point(
            (int(rng.integers(648)), int(rng.integers(1152))),
            fill=(v, v, min(255, v + 15)),
        )
    return img


@lru_cache(4)
def planet(seed):
    y, x = np.mgrid[-1.23:1.23:850j, -1.23:1.23:850j].astype("f")
    r = np.hypot(x, y)
    z = np.sqrt(np.maximum(0, 1 - r * r))
    light = np.maximum(0, -0.56 * x - 0.82 * y - 0.97 * z)
    tex = 0
    rng = np.random.default_rng(seed)
    for k in (8, 20, 40, 90, 150, 380):
        tex += (
            np.array(
                Image.fromarray(rng.normal(size=(k, k)).astype("f")).resize(
                    (850, 850), 3
                )
            )
            / k**0.37
        )
    glow = np.exp(-abs(r - 1) * 21) * np.clip(-x - y + 0.2, 0, 1)
    land = np.clip(0.6 + tex * 0.76 + 0.18 * np.sin(y * 110 + tex * 8), 0.1, 1.4)
    rgb = (
        [6, 9, 17]
        + (light * land)[..., None] * [98, 162, 201]
        + glow[..., None] * [210, 160, 96]
    )
    alpha = np.where(r <= 1, 255, glow * 245)
    return Image.fromarray(np.clip(np.dstack((rgb, alpha)), 0, 255).astype("uint8"))


def broll(path: Path, count: int):
    cmd = [
        "ffmpeg",
        "-nostdin",
        "-loglevel",
        "error",
        "-protocol_whitelist",
        "file",
        "-stream_loop",
        "-1",
        "-f",
        "mov",
        "-enable_drefs",
        "0",
        "-i",
        str(path),
        "-an",
        "-vf",
        "fps=30,scale=540:960:force_original_aspect_ratio=increase,crop=540:960",
        "-frames:v",
        str(count),
        "-pix_fmt",
        "rgb24",
        "-f",
        "rawvideo",
        "-",
    ]
    with sp.Popen(cmd, stdout=sp.PIPE) as proc:
        try:
            for i in range(count):
                buf = proc.stdout.read(540 * 960 * 3)
                if len(buf) != 540 * 960 * 3:
                    raise ValueError("Cannot decode MP4")
                yield Image.frombytes("RGB", (540, 960), buf)
        finally:
            proc.stdout.close()


def frames(p, sc, index, width, media):
    face, accent, cy, rate = styles[p["style"]]
    style = p["style"]
    bg = backdrop(index + 14, style)
    rng = random.Random(index)
    stars = [(rng.randrange(540), rng.randrange(960), rng.random()) for _ in range(135)]
    label = sc["label"]
    kind = sc["visual"]
    if kind == "Auto":
        s = sc["text"].lower()
        kind = next(
            (
                v
                for k, v in [
                    ("earth", "Eclipse"),
                    ("radio", "Signal"),
                    ("planet", "Orbit"),
                    ("star", "Stars"),
                    ("sound", "Signal"),
                    ("code", "Network"),
                ]
                if k in s
            ),
            "Type",
        )
    art = media.get(sc.get("asset"))
    clip = broll(art, sc["frames"]) if isinstance(art, Path) else None
    for f in range(sc["frames"]):
        t = f / sc["frames"]
        u = t * t * (3 - 2 * t)
        sec = f / 30
        now = sc["start"] + sec
        dx = int(36 + 34 * u)
        dy = int(45 + 25 * u)
        im = bg.crop((dx, dy, dx + 540, dy + 960))
        d = ImageDraw.Draw(im, "RGBA")
        for x, y, z in stars:
            x = (x - sec * rate * z * 10) % 540
            y = (y + sec * z * 4) % 960
            d.ellipse(
                (x, y, x + z * 1.65, y + z * 1.65),
                fill=(245, 250, 255, int(138 + 90 * sin(x + sec))),
            )
        center = cy * 960
        if clip:
            im = next(clip)
            d = ImageDraw.Draw(im, "RGBA")
        elif art:
            w = int(540 + 50 * u)
            im = ImageOps.fit(art, (w, int(w * 16 / 9))).crop(
                ((w - 540) // 2, 0, (w - 540) // 2 + 540, 960)
            )
            d = ImageDraw.Draw(im, "RGBA")
            d.rectangle((0, 0, 540, 960), fill=(0, 0, 0, 70))
        elif kind in ("Eclipse", "Orbit"):
            close = kind == "Eclipse"
            size = int((825 + u * 145 if close else 295 + 55 * u))
            X = 320 + 40 * u if close else 270
            Y = center + (221 if close else 0) - 30 * u
            if index % 2 and close:
                Y -= 120
            if not close:
                for r in (186, 231, 284, 347):
                    d.ellipse((X - r, Y - r, X + r, Y + r), outline=(185, 228, 255, 90))
            ball = planet(index).resize((size, size), 2)
            im.paste(ball, (int(X - size / 2), int(Y - size / 2)), ball)
            for j in range(1 if close else 3):
                a = sec * 0.52 * rate + index + j * 2
                r = [186, 231, 284][j]
                x = X + r * cos(a)
                y = Y + r * sin(a)
                if close:
                    x = 115 + 120 * u
                    y = center - 98 + 35 * u
                for b in range(26, 1, -3):
                    d.ellipse((x - b, y - b, x + b, y + b), fill=(255, 185, 110, 12))
                d.ellipse((x - 4, y - 4, x + 4, y + 4), fill="#fff7df")
        elif kind == "Signal":
            for j in range(6):
                r = (j * 49 + sec * 48) % 294
                d.ellipse(
                    (270 - r, center - r, 270 + r, center + r),
                    outline=(255, 198, 140, int(164 * (1 - r / 294))),
                )
            for x in range(20, 520, 4):
                amp = (
                    (1 + sin(sec * 6 + x / 43)) ** 2
                    * 22
                    * abs(sin(x * 1.7 + sec * 11))
                    * sin(pi * x / 540)
                )
                d.line((x, center - amp, x, center + amp + 1), fill=accent, width=2)
        elif kind == "Stars":
            for x, y, z in stars:
                a = (sec * 0.32 + z) % 1
                b = a**3 * 3
                d.line(
                    (
                        270 + (x - 270) * b,
                        center + (y - 480) * b,
                        270 + (x - 270) * b * 1.13,
                        center + (y - 480) * b * 1.13,
                    ),
                    fill=(218, 240, 255, int(255 * a)),
                    width=2,
                )
        elif kind == "Network":
            pts = [
                (
                    270 + 205 * cos(j * 2.4 + sec * 0.3),
                    center + 170 * sin(j * 1.7 + sec * 0.62),
                )
                for j in range(16)
            ]
            for x, y in pts:
                for a, b in pts:
                    if math.hypot(x - a, y - b) < 155:
                        d.line((x, y, a, b), fill=(124, 218, 255, 72))
                d.ellipse((x - 5, y - 5, x + 5, y + 5), fill=accent)
        else:
            for j in range(3):
                r = 145 + j * 29 + 12 * sin(sec * rate + j)
                d.arc(
                    (270 - r, center - r, 270 + r, center + r),
                    sec * 45 + j * 120,
                    sec * 45 + j * 120 + 119,
                    fill=accent,
                    width=2,
                )
        if style == "Modern technology explainer":
            for x in range(0, 540, 45):
                d.line((x, 82, x, 810), fill=(118, 222, 255, 32))
        if style == "Historical illustration":
            d.rectangle((22, 34, 518, 885), outline=accent, width=2)
        if style == "Dark mystery":
            d.rectangle((0, 0, 540, 960), fill=(18, 0, 6, 55))

        def txt(x, y, s, size, color, ft="Sans-Bold", limit=420):
            while size > 8 and font(size, ft).getlength(s) > limit:
                size -= 1
            d.text(
                (x, y),
                s,
                font=font(size, ft),
                anchor="mm",
                fill=color,
                stroke_width=1,
                stroke_fill="#09101b",
            )

        txt(
            264,
            96,
            "   ".join(p.get("brand", "REELFORGE").upper()),
            12,
            "white",
            limit=370,
        )
        ly = (
            center
            if kind == "Type"
            else (585 if style == "Minimal educational" else 185)
        )
        if style == "Animated storytelling":
            ly += 9 * sin(sec * 3)
        if kind == "Type" or sec < 2.4:
            txt(261, ly - 37, f" /  {index + 1:02}   ", 13, accent, "SansMono-Bold")
            txt(
                261,
                ly + 16 * (1 - min(1, sec * 4)) ** 2,
                label if style != "Dark mystery" else label[: 1 + int(sec * 18)],
                48 if kind == "Type" else 31,
                "white",
                face,
            )
        for a, b, i, words in sc["chunks"]:
            if a <= now < b:
                size = 32
                while font(size, face).getlength(" ".join(words)) > 410 and size > 12:
                    size -= 1
                ft = font(size, face)
                w = ft.getlength(" ".join(words))
                x = 252 - w / 2
                if w > 420:
                    raise ValueError("Split long caption word")
                d.rounded_rectangle(
                    (x - 12, 665, x + w + 12, 721), 10, fill=(4, 9, 16, 220)
                )
                for j, word in enumerate(words):
                    active = sc["words"][i + j] <= now < sc["words"][i + j + 1]
                    d.text(
                        (x, 691),
                        word,
                        anchor="lm",
                        font=ft,
                        fill=accent
                        if active and p["caption"] == "Highlight"
                        else "white",
                    )
                    x += ft.getlength(word + " ")
        d.rectangle(
            (57, 803, 57 + 404 * now / p["scenes"][-1]["end"], 805), fill=accent
        )
        fade = min(1, (f + 1) / 6, (sc["frames"] - f) / 6)
        if fade < 1:
            d.rectangle((0, 0, 540, 960), fill=(4, 8, 16, int((1 - fade) * 162)))
        yield im.tobytes()


def validate(movie):
    probe = json.loads(
        run("ffprobe", "-v", "error", "-show_streams", "-of", "json", movie).stdout
    )["streams"]
    v, a = probe[:2]
    log = run(
        "ffmpeg",
        "-hide_banner",
        "-i",
        movie,
        "-af",
        "silencedetect=n=-48dB:d=2,loudnorm=print_format=json",
        "-vf",
        "scale=270:480,blackdetect=d=0.4,freezedetect=d=2:n=-55dB",
        "-f",
        "null",
        "-",
    ).stderr.decode()
    stats = json.loads(log[log.rindex("{") : log.rindex("}") + 1])
    peak = float(stats["input_tp"])
    lufs = float(stats["input_i"])
    checks = {
        "encoding": v["codec_name"] == "h264"
        and v["pix_fmt"] == "yuv420p"
        and v["r_frame_rate"] == "30/1"
        and a["codec_name"] == "aac",
        "portrait": v["width"] * 16 == v["height"] * 9,
        "audio": -19 < lufs < -10 and peak < -1,
        "motion": "freeze_start" not in log and "black_start" not in log,
        "silence": "silence_start" not in log,
        "sync": abs(float(a["duration"]) - float(v["duration"])) < 0.2,
    }
    return dict(
        checks=checks,
        peak=peak,
        lufs=lufs,
        seconds=float(v["duration"]),
        width=v["width"],
        passQA=all(checks.values()),
    )


def compose(p, folder, duration, preview, media, progress):
    w = 540 if preview else 1080
    cinematic = p.get("mediaMode", "Procedural") != "Procedural"
    source_width = w if cinematic else 540
    progress("Rendering")
    cmd = [
        "ffmpeg",
        "-y",
        "-loglevel",
        "error",
        "-f",
        "rawvideo",
        "-pix_fmt",
        "rgb24",
        "-s",
        f"{source_width}x{source_width * 16 // 9}",
        "-r",
        "30",
        "-i",
        "-",
        "-i",
        str(folder / "voice.wav"),
    ]
    graph = "[1:a]highpass=f=72,acompressor=threshold=0.12:ratio=3:makeup=2[vo];"
    if p["music"]:
        cmd += ["-stream_loop", "-1", "-i", str(ROOT / "assets/orbit.m4a")]
        graph += f"[vo]asplit=2[key][dry];[2:a]atrim=duration={duration},volume=0.26,afade=in:d=0.5,afade=out:st={duration - 1.2}:d=1.2[bed];[bed][key]sidechaincompress=threshold=0.025:ratio=6:attack=12:release=350[duck];[dry][duck]amix=duration=first:normalize=0[m];[m]"
    else:
        graph += "[vo]"
    target_lufs = -16 if cinematic else -14
    graph += f"loudnorm=I={target_lufs}:TP=-2:LRA=8,aresample=48000[out]"
    movie = folder / "film.mp4"
    cmd += [
        "-filter_complex",
        graph,
        "-map",
        "0:v",
        "-map",
        "[out]",
        "-vf",
        f"scale={w}:-2:flags=lanczos,format=yuv420p",
        "-c:v",
        "libx264",
        "-preset",
        "veryfast",
        "-crf",
        "18",
        "-threads",
        "4",
        "-c:a",
        "aac",
        "-b:a",
        "192k",
        "-movflags",
        "+faststart",
        str(movie),
    ]
    with sp.Popen(cmd, stdin=sp.PIPE) as proc:
        try:
            for i, sc in enumerate(p["scenes"]):
                if cinematic:
                    from cinematic import frames as cinema_frames
                    for frame in cinema_frames(p, source_width, media):
                        proc.stdin.write(frame)
                    break
                for frame in frames(p, sc, i, w, media):
                    proc.stdin.write(frame)
        finally:
            proc.stdin.close()
        if proc.wait(timeout=120):
            raise ValueError("Encoding failed")
    progress("Quality Check")
    report = validate(movie)
    scenes = p["scenes"]
    unique = len(set(sc["text"].strip().casefold() for sc in scenes))
    visuals = len(set(sc.get("_renderAsset") or sc.get("asset") or sc["visual"] for sc in scenes))
    cues = [(a, b) for sc in scenes for a, b, *_ in sc["chunks"]]
    report["checks"].update(
        captions=bool(cues)
        and all(0 <= a < b <= duration + 0.01 for a, b in cues)
        and all(b <= c for (_, b), (c, _) in zip(cues, cues[1:])),
        distinct=unique == len(scenes),
    )
    if cinematic:
        target = p.get("duration", 45)
        # A generated idea should be a reasonably complete film, not a rushed 6-second clip.
        if p.get("idea"):
            report["checks"]["storyDuration"] = target * .65 <= duration <= target * 1.45
        report["checks"]["mediaCoverage"] = all((sc.get("_renderAsset") or sc.get("asset")) in media for sc in scenes)
    report["passQA"] = all(report["checks"].values())
    report["scores"] = {
        "narrative": round(
            100 * sum(3 <= len(sc["text"].split()) <= 28 for sc in scenes) / len(scenes)
        ),
        "audio": max(0, round(100 - 6 * abs(target_lufs - report["lufs"]))),
        "visuals": round(100 * visuals / len(scenes)),
        "captions": round(100 * sum(0.35 <= b - a <= 3 for a, b in cues) / len(cues)),
        "originality": round(100 * unique / len(scenes)),
    }
    (folder / "film.json").write_text(
        json.dumps(dict(project=p, report=report), indent=2)
    )
    return report


def render(p: dict, folder: Path, preview=False, media=None, progress=print) -> dict:
    folder.mkdir(exist_ok=True, parents=True)
    progress("Narration")
    duration = narrate(p, folder)
    return compose(p, folder, duration, preview, media or {}, progress)


if __name__ == "__main__":
    print(
        render(
            json.loads(Path(sys.argv[1]).read_text()),
            Path(sys.argv[2]),
            "--preview" in sys.argv,
        )
    )
