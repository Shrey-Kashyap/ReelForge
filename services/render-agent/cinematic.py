"""Native-resolution media edit, eased camera motion and short overlap transitions.

Generated model clips supply actual subject motion; stills receive only virtual camera motion.
"""
import math
import subprocess as sp
from functools import lru_cache
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont, ImageOps
from providers import validate_clip


@lru_cache(maxsize=64)
def font(size, bold=True):
    return ImageFont.truetype("DejaVuSans" + ("-Bold" if bold else "") + ".ttf", size)


def ease(x):
    return x * x * (3 - 2 * x)


def still_frame(image, width, height, t, direction):
    # Letterbox-free framing, with enough overscan for a restrained virtual lens move.
    z = 1.045
    if direction == "Push in":
        z += .085 * ease(t)
    elif direction == "Pull back":
        z += .085 * (1 - ease(t))
    elif direction in ("Pan left", "Pan right"):
        z += .10
    elif direction == "Locked":
        z += .012 * ease(t)  # enough movement to avoid a completely frozen still
    w, h = round(width * z), round(height * z)
    cover = ImageOps.fit(image, (w,h), method=Image.Resampling.LANCZOS, centering=(.5,.5))
    if direction == "Pan left":
        x = round((w-width) * (1-ease(t)))
    elif direction == "Pan right":
        x = round((w-width) * ease(t))
    else:
        x = (w-width)//2
    return cover.crop((x, (h-height)//2, x+width, (h-height)//2+height))


def video_frames(path, count, width, height):
    seconds = validate_clip(path)
    duration = count / 30
    # Do not repeat a shot. Retiming short model clips is preferable to a looping seam.
    if seconds < duration * .55:
        raise ValueError("Generated clip is too short for this narration; use longer model clips or split the scene")
    slow = max(1, duration/seconds * 1.06)
    graph = (f"setpts={slow:.6f}*PTS,fps=30,"
             f"scale={width}:{height}:force_original_aspect_ratio=increase,"
             f"crop={width}:{height},tpad=stop_mode=clone:stop_duration=0.15")
    cmd = ["ffmpeg", "-nostdin", "-loglevel", "error", "-protocol_whitelist", "file",
           "-f", "mov", "-enable_drefs", "0", "-i", str(path), "-an", "-vf", graph,
           "-frames:v", str(count), "-pix_fmt", "rgb24", "-f", "rawvideo", "-"]
    with sp.Popen(cmd, stdout=sp.PIPE) as proc:
        try:
            for _ in range(count):
                buf = proc.stdout.read(width * height * 3)
                if len(buf) != width*height*3:
                    raise ValueError("Generated clip ended before the scene")
                yield Image.frombytes("RGB", (width, height), buf)
        finally:
            proc.stdout.close()
            if proc.poll() is None:
                proc.terminate()
            proc.wait(timeout=10)


def captions(im, scene, now, p):
    width,height = im.size
    for a,b,i,words in scene["chunks"]:
        if not a <= now < b:
            continue
        d = ImageDraw.Draw(im, "RGBA")
        size = round(width * .043)
        ft = font(size)
        text = " ".join(words)
        while ft.getlength(text) > width*.8 and size > 14:
            size -= 1
            ft = font(size)
        x = (width-ft.getlength(text))/2
        y = round(height*.79)
        d.rounded_rectangle((x-width*.018, y-size*.7, width-x+width*.018, y+size*.7),
                            radius=round(width*.014), fill=(9,12,17,190))
        for j, word in enumerate(words):
            active = scene["words"][i+j] <= now < scene["words"][i+j+1]
            color = "#FFDC9B" if active and p["caption"] == "Highlight" else "#FFFFFF"
            d.text((x,y),word,font=ft,anchor="lm",fill=color,stroke_width=max(1,width//650),stroke_fill="#111318")
            x += ft.getlength(word+" ")
        break
    return im


def frames(p, width, media):
    height=width*16//9
    last=None
    for scene in p["scenes"]:
        key = scene.get("_renderAsset") or scene.get("asset")
        if key not in media:
            raise ValueError("Cinematic scene missing media; generate its assets or choose an upload")
        asset=media[key]
        source = video_frames(asset, scene["frames"], width, height) if isinstance(asset, Path) else None
        last_raw = None
        transition = min(9, scene["frames"]//4)
        try:
            for i in range(scene["frames"]):
                t=i/max(1,scene["frames"]-1)
                raw=next(source) if source is not None else still_frame(asset, width, height,t,scene.get("motion","Push in"))
                im=raw
                if last is not None and i < transition:
                    # Match cut without a black gap; never blend burned-in captions.
                    im=Image.blend(last, raw, ease((i+1)/transition))
                last_raw=raw
                im=captions(im.copy(),scene,scene["start"]+i/30,p)
                yield im.tobytes()
        finally:
            if source is not None:
                source.close()
        last=last_raw
