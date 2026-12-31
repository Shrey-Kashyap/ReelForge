"""Explicit, operator-configured media providers. No automatic paid fallback."""
import base64
import hashlib
import io
import json
import os
import re
import sqlite3
import subprocess
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlsplit

import requests
from PIL import Image

MAX_MEDIA = 20_000_000
MAX_JSON = 28_000_000
FLUX = "@cf/black-forest-labs/flux-1-schnell"
MODES = ("Procedural", "AI images", "AI video")
ROOT = Path(__file__).resolve().parents[2]


def setting_int(name, default, low, high):
    try:
        result = int(os.getenv(name, str(default)))
    except ValueError:
        raise ValueError(f"{name} must be an integer") from None
    if not low <= result <= high:
        raise ValueError(f"{name} must be between {low} and {high}")
    return result


def service_url(value, localhost_only=False):
    p = urlsplit(value)
    loopback = p.hostname in ("localhost", "127.0.0.1", "::1")
    if (not p.hostname or p.username or p.password or p.query or p.fragment
        or (localhost_only and not loopback)
        or (p.scheme != "https" and not (p.scheme == "http" and loopback))):
        raise ValueError("Provider URL must be HTTPS or loopback HTTP without credentials")
    return value.rstrip("/")


def request(method, url, *, cap=MAX_JSON, timeout=120, **kwargs):
    # Don't expose endpoint credentials, response text or prompts in failed job reports.
    try:
        with requests.request(method, url, timeout=timeout, stream=True,
                              allow_redirects=False, **kwargs) as r:
            if not 200 <= r.status_code < 300:
                raise ValueError(f"AI provider returned HTTP {r.status_code}; check model, quota and credentials")
            data = bytearray()
            for chunk in r.iter_content(65536):
                data.extend(chunk)
                if len(data) > cap:
                    raise ValueError("AI provider response exceeded size limit")
            return bytes(data)
    except requests.RequestException:
        raise ValueError("AI provider connection failed or timed out") from None


def read_json(data):
    try:
        res = json.loads(data)
        if not isinstance(res, dict):
            raise ValueError
        return res
    except (ValueError, UnicodeDecodeError):
        raise ValueError("AI provider returned malformed JSON") from None


def cloudflare_image(prompt, seed):
    account = os.getenv("RF_CF_ACCOUNT_ID", "")
    token = os.getenv("RF_CF_API_TOKEN", "")
    if not re.fullmatch(r"[a-fA-F0-9]{32}", account) or not token:
        raise ValueError("AI images requires RF_CF_ACCOUNT_ID and RF_CF_API_TOKEN on the render agent")
    data = read_json(request("POST",
        f"https://api.cloudflare.com/client/v4/accounts/{account}/ai/run/{FLUX}",
        headers={"Authorization": "Bearer " + token},
        json={"prompt": prompt[:2048], "seed": seed, "steps": setting_int("RF_CF_STEPS", 4, 1, 8)}))
    try:
        if data.get("success") is False:
            raise ValueError
        raw = base64.b64decode(data["result"]["image"], validate=True)
    except (KeyError, TypeError, ValueError):
        raise ValueError("Cloudflare did not return an image; check quota and model access") from None
    if len(raw) > MAX_MEDIA:
        raise ValueError("Generated image exceeds 20 MB")
    return raw


def workflow_bytes(mode, name=None):
    name = name or ("RF_COMFY_VIDEO_WORKFLOW" if mode == "AI video" else "RF_COMFY_IMAGE_WORKFLOW")
    path = os.getenv(name)
    if not path:
        raise ValueError(f"Set {name} to an exported ComfyUI API workflow on the agent")
    try:
        file = Path(path)
        if file.stat().st_size > 1_000_000:
            raise ValueError("ComfyUI workflow exceeds 1 MB")
        raw = file.read_bytes()
        graph = read_json(raw)
        if not graph or not all(isinstance(v, dict) and "class_type" in v and "inputs" in v for v in graph.values()):
            raise ValueError("ComfyUI workflow must use exported API format")
        if b"{{PROMPT}}" not in raw:
            raise ValueError("ComfyUI workflow must include a {{PROMPT}} placeholder")
        return raw
    except OSError:
        raise ValueError(f"Cannot read {name}") from None


def substitute(value, replacements):
    if isinstance(value, dict):
        return {k: substitute(v, replacements) for k, v in value.items()}
    if isinstance(value, list):
        return [substitute(v, replacements) for v in value]
    if isinstance(value, str):
        if value in replacements:
            return replacements[value]
        # Numeric placeholders must occupy the whole input, only prompt may be embedded.
        return value.replace("{{PROMPT}}", replacements["{{PROMPT}}"])
    return value


def comfy_upload(path):
    """Put a reference image in ComfyUI's input folder and return the name LoadImage expects."""
    url = service_url(os.getenv("RF_COMFY_URL", "http://127.0.0.1:8188"), localhost_only=True)
    raw = Path(path).read_bytes()
    if len(raw) > MAX_MEDIA:
        raise ValueError("Reference image exceeds 20 MB")
    validated_image(raw)
    name = "rf-" + hashlib.sha256(raw).hexdigest()[:24] + Path(path).suffix.lower()
    res = read_json(request("POST", url + "/upload/image", files={"image": (name, raw)},
                            data={"type": "input", "overwrite": "true"}))
    stored, folder = res.get("name"), res.get("subfolder") or ""
    if not isinstance(stored, str) or not isinstance(folder, str) or not stored:
        raise ValueError("ComfyUI did not accept the reference image")
    return f"{folder}/{stored}" if folder else stored


def comfy_media(prompt, seed, mode, raw_workflow, seconds=5, image=None):
    url = service_url(os.getenv("RF_COMFY_URL", "http://127.0.0.1:8188"), localhost_only=True)
    replacements = {"{{PROMPT}}": prompt, "{{SEED}}": seed,
                    "{{WIDTH}}": 576, "{{HEIGHT}}": 1024, "{{SECONDS}}": seconds,
                    "{{FRAMES}}": seconds * 24 + 1}
    if image:
        replacements["{{IMAGE}}"] = image
    graph = substitute(read_json(raw_workflow), replacements)
    client_id = str(uuid.uuid4())
    result = read_json(request("POST", url + "/prompt", json={"prompt": graph, "client_id": client_id}))
    ident = result.get("prompt_id")
    if not isinstance(ident, str) or not re.fullmatch(r"[a-zA-Z0-9-]{1,80}", ident):
        raise ValueError("ComfyUI did not accept the workflow")
    deadline = time.monotonic() + setting_int("RF_COMFY_TIMEOUT", 900, 30, 3600)
    while time.monotonic() < deadline:
        history = read_json(request("GET", url + "/history/" + ident, timeout=30))
        if ident not in history:
            time.sleep(2)
            continue
        entry = history[ident]
        if entry.get("status", {}).get("status_str") == "error":
            raise ValueError("ComfyUI workflow execution failed; inspect its local console")
        if not entry.get("status", {}).get("completed", False):
            time.sleep(2)
            continue
        output_node = os.getenv("RF_COMFY_OUTPUT_NODE")
        for key, output in entry.get("outputs", {}).items():
            if output_node and key != output_node:
                continue
            for group in (("videos", "gifs", "images") if mode == "AI video" else ("images",)):
                for obj in output.get(group, []):
                    name, folder = obj.get("filename", ""), obj.get("subfolder", "")
                    if not isinstance(name, str) or not isinstance(folder, str):
                        continue
                    if not name or Path(name).name != name or "/" in name or "\\" in name or any(part in ("..", ".") for part in folder.replace("\\", "/").split("/")) or folder.startswith(("/", "\\")):
                        continue
                    ext = Path(name).suffix.lower()
                    if (mode == "AI video" and ext != ".mp4") or (mode != "AI video" and ext not in (".jpeg", ".jpg", ".png")):
                        continue
                    if obj.get("type") != "output":
                        continue
                    return request("GET", url + "/view", params={"filename": name, "subfolder": folder, "type": "output"}, cap=MAX_MEDIA)
        raise ValueError("ComfyUI workflow did not save the requested image or MP4 output")
    raise ValueError("ComfyUI generation timed out; inspect its queue before retrying")


def validated_image(raw):
    try:
        image = Image.open(io.BytesIO(raw), formats=["JPEG", "PNG"])
        if image.width * image.height > 20_000_000 or min(image.size) < 256:
            raise ValueError("Image too large or too small")
        image.load()
        image = image.convert("RGB")
        return image
    except (OSError, Image.DecompressionBombError):
        raise ValueError("Provider returned an invalid image") from None


def validate_clip(path):
    try:
        p = subprocess.run(["ffprobe", "-v", "error", "-protocol_whitelist", "file",
                            "-f", "mov", "-enable_drefs", "0", "-select_streams", "v:0",
                            "-show_entries", "stream=width,height,duration", "-of", "json", str(path)],
                           check=True, capture_output=True, timeout=20)
        v = json.loads(p.stdout)["streams"][0]
        seconds = float(v["duration"])
        if not 1 <= seconds <= 60 or min(v["width"], v["height"]) < 256 or v["width"] * v["height"] > 20_000_000:
            raise ValueError
        return seconds
    except (subprocess.SubprocessError, ValueError, KeyError, IndexError):
        raise ValueError("AI video must be a decodable 1–60 second MP4 at 256px or above") from None


def take_quota(cache, provider):
    limit = setting_int("RF_MEDIA_DAILY_LIMIT", 12, 1, 100)
    day = datetime.now(timezone.utc).date().isoformat()
    with sqlite3.connect(cache / "quota.sqlite3", timeout=10) as db:
        db.execute("CREATE TABLE IF NOT EXISTS counts (day TEXT, provider TEXT, n INTEGER, PRIMARY KEY(day,provider))")
        db.execute("BEGIN IMMEDIATE")
        n = db.execute("SELECT n FROM counts WHERE day=? AND provider=?", (day, provider)).fetchone()
        if n and n[0] >= limit:
            raise ValueError(f"Agent media generation limit reached ({limit}/UTC day for {provider})")
        db.execute("INSERT INTO counts VALUES (?,?,1) ON CONFLICT(day,provider) DO UPDATE SET n=n+1", (day, provider))


def mpt_settings():
    base = service_url(os.getenv("RF_MPT_URL", "http://127.0.0.1:8080"), localhost_only=True)
    if urlsplit(base).path:
        raise ValueError("RF_MPT_URL must be a loopback origin without a path")
    source = os.getenv("RF_MPT_SOURCE", "pexels")
    if source not in ("pexels", "pixabay"):
        raise ValueError("RF_MPT_SOURCE must be pexels or pixabay")
    return base, source, os.getenv("RF_MPT_VOICE", "en-US-JennyNeural-Female")


def moneyprinter_clip(settings, narration, terms, seconds):
    """Use the pre-overlay footage only. Never follow a task-supplied host."""
    base, source, voice = settings
    token = os.getenv("RF_MPT_API_KEY")
    headers = {"x-api-key": token} if token else {}
    deadline = time.monotonic() + setting_int("RF_MPT_TIMEOUT", 300, 10, 1800)

    def api(method, route, **kwargs):
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise ValueError("MoneyPrinterTurbo timed out. Check local tasks before retrying.")
        raw = request(method, base + route, headers=headers, timeout=min(60, remaining),
                      cap=MAX_MEDIA if route.startswith("/tasks/") else 1_000_000, **kwargs)
        if route.startswith("/tasks/"):
            return raw
        result = read_json(raw)
        if result.get("status") != 200 or not isinstance(result.get("data"), dict):
            raise ValueError("Invalid MoneyPrinterTurbo response")
        return result["data"]

    job = api("POST", "/api/v1/videos", json={
        "video_subject": terms[0], "video_script": narration, "video_terms": terms,
        "video_source": source, "video_aspect": "9:16", "video_count": 1,
        "voice_name": voice, "video_clip_duration": seconds,
        "subtitle_enabled": False, "bgm_type": "", "bgm_volume": 0,
    })
    task = job.get("task_id")
    if not isinstance(task, str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,100}", task):
        raise ValueError("Invalid MoneyPrinterTurbo task ID")
    while True:
        data = api("GET", "/api/v1/tasks/" + task)
        if data.get("state") == 1:
            clips = data.get("combined_videos")
            if not isinstance(clips, list) or not clips or not isinstance(clips[0], str):
                raise ValueError("MoneyPrinterTurbo returned no combined footage")
            path = urlsplit(clips[0]).path
            if not re.fullmatch(r"/tasks/" + task + r"/combined-[0-9]+[.]mp4", path):
                raise ValueError("Unexpected MoneyPrinterTurbo artifact path")
            return api("GET", path)
        if data.get("state") != 4:
            raise ValueError("MoneyPrinterTurbo task failed or returned unknown state")
        time.sleep(2)


def generate_media(project, media, folder, progress=print):
    """Generate missing scene media, caching private results and emitting provenance."""
    mode = project.get("mediaMode", "Procedural")
    if mode not in MODES:
        raise ValueError("Unsupported media mode")
    if mode == "Procedural":
        return []
    missing = [s for s in project["scenes"] if not s.get("asset")]
    max_shots = setting_int("RF_MEDIA_MAX_SHOTS", 8, 1, 16)
    if len(missing) > max_shots:
        raise ValueError(f"This project needs {len(missing)} generated shots; agent limit is {max_shots}")
    provider = os.getenv("RF_IMAGE_PROVIDER", "") if mode == "AI images" else os.getenv("RF_VIDEO_PROVIDER", "comfyui")
    if missing and mode == "AI video" and provider not in ("comfyui", "moneyprinterturbo"):
        raise ValueError("Set RF_VIDEO_PROVIDER=comfyui or moneyprinterturbo")
    mpt = mpt_settings() if missing and mode == "AI video" and provider == "moneyprinterturbo" else None
    if missing and mode == "AI images" and provider not in ("cloudflare", "comfyui"):
        raise ValueError("Set RF_IMAGE_PROVIDER=cloudflare or comfyui; no unconfigured fallback")
    workflow = workflow_bytes(mode) if missing and provider == "comfyui" else b""
    cache = Path(os.getenv("RF_MEDIA_CACHE", str(ROOT / "out" / "media-cache")))
    cache.mkdir(parents=True, exist_ok=True, mode=0o700)
    provenance = []
    # Stable continuity seed and shared world details. Determinism is a hint, not identity lock.
    continuity = project.get("continuity", "").strip() or f"{project['title']}; consistent setting, cast, wardrobe, props and lighting"
    seed = int(hashlib.sha256(continuity.encode()).hexdigest()[:8], 16)
    for i, scene in enumerate(project["scenes"]):
        if scene.get("asset"):
            provenance.append({"scene": i+1, "provider": "owner upload"})
            continue
        direction = scene.get("prompt") or f"{scene['label']}. Visualize the action: {scene['text']}"
        motion = scene.get("motion", "Push in")
        prompt = (f"Vertical 9:16 cinematic film shot, {project['style']}. Continuity bible: {continuity}. "
                  f"Shot {i+1}: {direction}. Camera: {motion}. Photographic lighting, natural composition, coherent physical space. "
                  "No captions, watermarks, logos or written text in the picture. Keep important subjects in the central safe area.")[:2048]
        shot_seconds = max(3, min(16, (scene["frames"] + 29) // 30 if scene.get("frames") else round(len(scene["text"].split()) / 2.3 + .8)))
        key = hashlib.sha256(json.dumps([provider, mode, prompt, seed, shot_seconds, hashlib.sha256(workflow).hexdigest(), os.getenv("RF_CF_STEPS", "4")]).encode()).hexdigest()
        if mpt:
            terms = [t.strip() for t in scene.get("stockTerms", "").split(",") if t.strip()][:5]
            if not terms:
                terms = [scene.get("label") or project["title"]]
            key = hashlib.sha256(json.dumps(["mpt-v1", mpt, scene["text"], terms, shot_seconds]).encode()).hexdigest()
        ext = ".mp4" if mode == "AI video" else ".jpg"
        path = cache / (key + ext)
        hit = path.exists()
        if not hit:
            take_quota(cache, provider)
            if mpt:
                progress(f"MoneyPrinterTurbo footage {i+1}/{len(project['scenes'])}")
                raw = moneyprinter_clip(mpt, scene["text"], terms, shot_seconds)
            elif provider == "cloudflare":
                raw = cloudflare_image(prompt, seed)
            else:
                raw = comfy_media(prompt, seed, mode, workflow, shot_seconds)
            temp = cache / (key + "-" + uuid.uuid4().hex + ext)
            try:
                if mode == "AI video":
                    temp.write_bytes(raw)
                    validate_clip(temp)
                else:
                    validated_image(raw).save(temp, "JPEG", quality=95)
                temp.chmod(0o600)
                temp.replace(path)
            finally:
                temp.unlink(missing_ok=True)
        asset = "generated-" + key
        scene["_renderAsset"] = asset
        if mode == "AI video":
            validate_clip(path)
            media[asset] = path
        else:
            if path.stat().st_size > MAX_MEDIA:
                raise ValueError("Cached image exceeds size limit")
            media[asset] = validated_image(path.read_bytes())
        provenance.append({"scene": i+1, "provider": provider, "model": FLUX if provider == "cloudflare" else "operator workflow", "seed": seed, "cacheHit": hit, "kind": mode})
        if mpt:
            provenance[-1].update(model=mpt[1], kind="stock footage", terms=terms)
            provenance[-1].pop("seed")
    return provenance


def external_speech(text, delivery, speed):
    import numpy as np
    import soundfile as sf
    base = service_url(os.getenv("RF_TTS_API_BASE", ""))
    model, voice = os.getenv("RF_TTS_MODEL"), os.getenv("RF_TTS_VOICE")
    if not model or not voice:
        raise ValueError("Configure RF_TTS_MODEL and RF_TTS_VOICE before using external TTS")
    token = os.getenv("RF_TTS_API_KEY", "")
    headers = {"Authorization": "Bearer " + token} if token else {}
    payload = {"model": model, "voice": voice, "input": text, "speed": speed, "response_format": "wav"}
    if os.getenv("RF_TTS_SUPPORTS_INSTRUCTIONS") == "yes":
        payload["instructions"] = f"Perform this as a connected cinematic narration. Delivery: {delivery}. Use natural emphasis and pauses. No music."
    raw = request("POST", base + "/audio/speech", headers=headers, json=payload, cap=MAX_MEDIA)
    try:
        audio, sr = sf.read(io.BytesIO(raw), dtype="float32", always_2d=True)
        if not 8000 <= sr <= 96000 or not 0.1 <= len(audio)/sr <= 120:
            raise ValueError
        mono = audio.mean(axis=1)
        if not np.isfinite(mono).all():
            raise ValueError
        if sr != 24000:
            output = subprocess.run(["ffmpeg","-v","error","-f","f32le","-ar",str(sr),"-ac","1","-i","-",
                "-ar","24000","-f","f32le","-"],input=mono.astype("float32").tobytes(),capture_output=True,check=True,timeout=30)
            mono = np.frombuffer(output.stdout,dtype="float32")
        return mono, 24000
    except (ValueError, OSError, subprocess.SubprocessError, sf.SoundFileError):
        raise ValueError("TTS endpoint must return a valid bounded WAV file") from None
