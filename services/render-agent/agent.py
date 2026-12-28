from film import ROOT, render
from providers import generate_media
from pathlib import Path
from PIL import Image
import sys, os, threading, tempfile, requests, time, json, io

sys.path.insert(0, str(ROOT / "services/content-engine"))
from plan import generate


def config():
    env = {}
    if (ROOT / ".dev.vars").exists():
        for line in (ROOT / ".dev.vars").read_text().splitlines():
            if "=" in line:
                k, v = line.split("=", 1)
                env[k] = v.strip('"')
    env.update(os.environ)
    origin = env["ORIGIN"]
    if not origin.startswith("https://") and origin != "http://127.0.0.1:8787":
        raise ValueError("HTTPS required")
    return origin + "/api/agent/", env["AGENT_KEY"]


def work(base: str, key: str) -> bool:
    def call(path, data=b"", lease="", method="POST"):
        r = requests.request(
            method,
            base + path,
            headers={"Authorization": "Bearer " + key, "X-Lease": lease},
            data=data,
            timeout=120,
            allow_redirects=False,
        )
        r.raise_for_status()
        return r

    j = call("claim").json()
    if not j:
        return False
    prefix = j["id"] + "/"
    stop = threading.Event()

    def send(step, data=b""):
        print(j["id"], step, flush=True)
        return call(prefix + step, data, j["lease"])

    def heartbeat():
        while not stop.wait(30):
            try:
                send("beat")
            except requests.RequestException:
                return

    threading.Thread(target=heartbeat, daemon=True).start()
    try:
        with tempfile.TemporaryDirectory() as tmp:
            p = json.loads(j["project"])
            if p["idea"]:
                p = generate(p)
            send("Assets")
            media = {}
            for sc in p["scenes"]:
                if asset := sc.get("asset"):
                    raw = call("asset/" + asset, method="GET").content
                    if raw[4:8] == b"ftyp":
                        clip = Path(tmp) / (asset + ".mp4")
                        clip.write_bytes(raw)
                        media[asset] = clip
                        continue
                    img = Image.open(io.BytesIO(raw), formats=["JPEG", "PNG"])
                    if img.width * img.height > 20000000:
                        raise ValueError("Image exceeds 20 megapixels")
                    img.thumbnail((1600, 1600))
                    media[asset] = img.convert("RGB")
            folder = Path(tmp)
            provenance = generate_media(p, media, folder, print)
            report = render(p, folder, p["preview"], media, send)
            for scene in p["scenes"]:
                scene.pop("_renderAsset", None)
            report["media"] = provenance
            report["continuity"] = p.get("continuity", "")
            report["scenes"] = p["scenes"]
            report["title"] = p["title"]
            report["description"] = p["description"]
            for fmt in ["wav", "srt", "vtt", "json", "mp4"]:
                path = folder / ("voice.wav" if fmt == "wav" else "film." + fmt)
                if path.stat().st_size > 69000000:
                    raise ValueError("Media exceeds 69 MB. Shorten the film.")
                with path.open("rb") as f:
                    send(fmt, f)
            send("Review", json.dumps(report))
    except Exception as ex:
        reason = (
            str(ex)[:220]
            if isinstance(ex, ValueError)
            else type(ex).__name__
            + " during rendering. Check model files, assets and agent configuration."
        )
        print(reason, flush=True)
        send("Failed", reason.encode())
    finally:
        stop.set()
    return True


if __name__ == "__main__":
    base, key = config()
    while True:
        try:
            if not work(base, key):
                time.sleep(15)
        except requests.RequestException:
            time.sleep(20)
