"""Full-film MoneyPrinterTurbo renderer for the CLI and Studio agent."""
import json, os, re, subprocess, time
from pathlib import Path
from urllib.parse import urlsplit

from providers import ROOT, service_url, request, setting_int, read_json, take_quota
from film import validate

def mpt_settings():
    base = service_url(os.getenv("RF_MPT_URL", "http://127.0.0.1:8080"), localhost_only=True)
    if urlsplit(base).path:
        raise ValueError("RF_MPT_URL must be a loopback origin without a path")
    source = os.getenv("RF_MPT_SOURCE", "pexels")
    if source not in ("pexels", "pixabay"):
        raise ValueError("RF_MPT_SOURCE must be pexels or pixabay")
    return base, source, os.getenv("RF_MPT_VOICE", "en-US-JennyNeural-Female")


def submit(settings, narration, terms, seconds, title, rate):
    """Never follow a task-supplied host."""
    base, source, voice = settings
    token = os.getenv("RF_MPT_API_KEY")
    headers = {"x-api-key": token} if token else {}
    deadline = time.monotonic() + setting_int("RF_MPT_TIMEOUT", 300, 10, 1800)

    def api(method, route, **kwargs):
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise ValueError("MoneyPrinterTurbo timed out. Check local tasks before retrying.")
        raw = request(method, base + route, headers=headers, timeout=min(60, remaining),
                      cap=100_000_000 if route.startswith("/tasks/") else 1_000_000, **kwargs)
        if route.startswith("/tasks/"):
            return raw
        result = read_json(raw)
        if result.get("status") != 200 or not isinstance(result.get("data"), dict):
            raise ValueError("Invalid MoneyPrinterTurbo response")
        return result["data"]

    job = api("POST", "/api/v1/videos", json={
        "video_subject": title, "video_script": narration, "video_terms": terms,
        "video_source": source, "video_aspect": "9:16", "video_count": 1,
        "voice_name": voice, "video_clip_duration": seconds,
        "video_concat_mode":"sequential", "video_transition_mode":"FadeIn",
        "voice_rate":rate, "subtitle_position":"bottom", "subtitle_enabled": True, "bgm_type": "", "bgm_volume": 0,
    })
    task = job.get("task_id")
    if not isinstance(task, str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,100}", task):
        raise ValueError("Invalid MoneyPrinterTurbo task ID")
    while True:
        data = api("GET", "/api/v1/tasks/" + task)
        if data.get("state") == 1:
            def fetch(field, pattern):
                value = data.get(field)
                if field == "videos" and isinstance(value, list) and value:
                    value = value[0]
                path = urlsplit(value).path if isinstance(value,str) else ""
                if not re.fullmatch(r"/tasks/" + task + "/" + pattern, path):
                    raise ValueError("Missing or invalid MoneyPrinterTurbo " + field)
                return api("GET", path)
            return (fetch("videos", r"final-[0-9]+[.]mp4"),
                    fetch("subtitle_path", r"subtitle[.]srt"),
                    fetch("audio_file", r"audio[.]mp3"))
        if data.get("state") != 4:
            raise ValueError("MoneyPrinterTurbo task failed or returned unknown state")
        time.sleep(2)


def render_turbo(project, folder, preview=False, progress=print):
    scenes = project["scenes"]
    if any(s.get("asset") for s in scenes):
        raise ValueError("Full MoneyPrinterTurbo jobs require stock footage. Remove uploads before rendering.")
    if project.get("mediaMode") in ("AI images","AI video"):
        from directed import render
        return render(project,folder,preview,progress)
    if os.getenv("RF_ENGINE") == "cinematic":
        from reel import render_project
        looks = {"Fictional horror stories": "noir_cold", "History and civilizations": "warm_memory"}
        project.setdefault("look", looks.get(project.get("niche"), "teal_orange"))
        return render_project(project, folder, "mpt", preview, progress=progress)
    genre = project.get("niche", "")
    slow = genre in ("Fictional horror stories", "Space and astronomy", "Psychology and philosophy")
    settings = mpt_settings()
    terms = []
    for scene in scenes:
        keywords = scene.get("stockTerms") or scene.get("label") or project["title"]
        terms.extend(t.strip()[:80] for t in keywords.split(",") if t.strip())
    narration = "\n".join(s["text"].strip() for s in scenes)
    cache = Path(os.getenv("RF_MEDIA_CACHE", str(ROOT / "out" / "media-cache")))
    cache.mkdir(parents=True, exist_ok=True, mode=0o700)
    take_quota(cache, "moneyprinterturbo")
    progress("Narration")
    movie, subtitles, voice = submit(settings, narration, terms[:32], 5 if slow else 3,
                                     project["title"], .94 if slow else 1.03)
    progress("Rendering")
    source = folder / "turbo.mp4"
    source.write_bytes(movie)
    speech = folder / "turbo.mp3"
    speech.write_bytes(voice)
    captions = folder / "film.srt"
    captions.write_text(subtitles.decode("utf-8-sig"), encoding="utf8")

    def convert(path, fmt, *args):
        subprocess.run(["ffmpeg","-nostdin","-v","error","-y","-protocol_whitelist","file",
                        "-f",fmt,"-i",str(path),*map(str,args)],check=True,timeout=420)
    width = 540 if preview else 1080
    convert(source,"mov","-map","0:v:0","-map","0:a:0","-vf",
            f"scale={width}:{width*16//9}:force_original_aspect_ratio=increase,crop={width}:{width*16//9},setsar=1,fps=30",
            "-c:v","libx264","-crf","17","-preset","fast","-pix_fmt","yuv420p",
            "-af","loudnorm=I=-15:TP=-2:LRA=8","-ar","48000","-c:a","aac","-b:a","192k",
            "-movflags","+faststart",folder/"film.mp4")
    convert(speech,"mp3","-ar","24000","-ac","1",folder/"voice.wav")
    convert(captions,"srt",folder/"film.vtt")
    source.unlink()
    speech.unlink()
    progress("Quality Check")
    report = validate(folder/"film.mp4")
    target = project.get("duration",45)
    report["checks"].update(captions="-->" in (folder/"film.vtt").read_text(),
                            storyDuration=target*.8 <= report["seconds"] <= target*1.2)
    report["passQA"] = all(report["checks"].values())
    report["media"] = [dict(provider="moneyprinterturbo", model=settings[1], genre=genre,
                            terms=terms[:32], kind="complete film")]
    (folder/"film.json").write_text(json.dumps(dict(project=project,report=report),indent=2))
    return report
