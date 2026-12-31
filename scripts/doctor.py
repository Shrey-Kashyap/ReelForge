"""Check this machine for the cinematic engine. Works on Windows, Linux and macOS.

    python scripts/doctor.py
"""
import importlib.util
import os
import platform
import shutil
import subprocess as sp
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "services/render-agent"))


def output(*cmd):
    try:
        return sp.run(cmd, capture_output=True, text=True, timeout=30, check=True).stdout.strip()
    except (OSError, sp.SubprocessError):
        return ""


def main():
    problems = []

    def check(ok, label, fix):
        print(("OK   " if ok else "MISS ") + label)
        if not ok:
            problems.append(f"{label}: {fix}")

    print(f"{platform.system()} {platform.release()}, {os.cpu_count()} CPU threads")
    gpu = output("nvidia-smi", "--query-gpu=name,memory.total", "--format=csv,noheader")
    print("NVIDIA GPU:", gpu or "none found (the cinematic engine does not need one)")
    check(sys.version_info >= (3, 11), "Python 3.11+", "install a newer Python")
    for module in ("numpy", "scipy", "PIL", "soundfile", "requests", "kokoro_onnx"):
        check(importlib.util.find_spec(module) is not None, f"package {module}",
              "pip install -r services/render-agent/requirements.txt")
    check(bool(shutil.which("ffprobe")), "ffprobe", "install a full FFmpeg build and add it to PATH")
    check(" rubberband " in output("ffmpeg", "-hide_banner", "-filters"), "FFmpeg with rubberband",
          "install a full FFmpeg build (on Windows, the gyan.dev 'full' build)")
    for name in ("kokoro-v1.0.onnx", "voices-v1.0.bin"):
        check((ROOT / "models" / name).is_file(), f"model {name}",
              "run sh scripts/models.sh (on Windows use Git Bash)")
    if importlib.util.find_spec("PIL"):
        from PIL import ImageFont, features
        from cine.captions import font_name
        for label, sample in (("English", "a"), ("Hindi", "\u0915")):
            try:
                ImageFont.truetype(font_name(sample), 20)
                check(True, f"{label} caption font", "")
            except (OSError, ValueError):
                check(False, f"{label} caption font", "install DejaVu or Noto Sans Devanagari fonts")
        print("Complex text shaping (Hindi):", "yes" if features.check("raqm") else "no")
    print("\n".join(["", "To fix:", *problems]) if problems else "\nReady.")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
