"""Independent local CLI: idea or written storyboard → reviewable MP4. Never publishes."""
import argparse
import json
import os
import sys
from pathlib import Path

from film import ROOT
from turbo import render_turbo
from providers import MODES

sys.path.insert(0, str(ROOT / "services/content-engine"))
from plan import generate, presets

DEFAULT = dict(title="Untitled film", brand="ReelForge", niche="Fictional horror stories",
    style="Cinematic documentary", voice="af_heart", speed=.96, music=True, caption="Plain",
    duration=45, audience="Curious adults", description="", continuity="", idea="", sources="",
    mediaMode="Procedural", pause=.38, scenes=[])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--idea")
    source.add_argument("--prompt", help="Generate a directed reel using Qwen, ComfyUI and MoneyPrinterTurbo")
    source.add_argument("--project", type=Path)
    parser.add_argument("--out", type=Path, required=True, help="New output directory")
    parser.add_argument("--media-mode", choices=MODES)
    parser.add_argument("--genre", choices=sorted(presets))
    parser.add_argument("--duration", type=int, choices=range(15, 61), metavar="15-60")
    parser.add_argument("--preview", action="store_true", help="540x960 export; generated assets are cached")
    args=parser.parse_args()
    if args.out.exists() and any(args.out.iterdir()):
        parser.error("Output directory is not empty; choose a fresh directory")
    p = dict(DEFAULT)
    if args.prompt is not None:
        if not args.prompt.strip():
            parser.error("Enter a nonblank prompt")
        args.idea = args.prompt
        p.update(mediaMode="AI video",caption="Highlight",music=False)
    if args.idea:
        p["idea"] = args.idea
    else:
        try:
            p.update(json.loads(args.project.read_text()))
        except (OSError, ValueError, TypeError):
            parser.error("Invalid project JSON")
    if args.media_mode:
        p["mediaMode"]=args.media_mode
    if args.genre:
        p["niche"]=args.genre
    if args.duration:
        p["duration"]=args.duration
    if not 15 <= p["duration"] <= 60:
        parser.error("duration must be 15–60 seconds")
    if len(p["idea"]) > 250:
        parser.error("idea must be 250 characters or fewer; use a written project for more detail")
    if p["idea"]:
        print("Planning", flush=True)
        p=generate(p)
    if not 1 <= len(p["scenes"]) <= 16:
        parser.error("Supply 1–16 scenes or an idea")
    for scene in p["scenes"]:
        if not scene.get("text", "").strip() or len(scene["text"]) > 320:
            parser.error("Every scene needs 1–320 characters of narration")
        if scene.get("asset"):
            parser.error("Direct CLI does not resolve Studio upload IDs; use Studio or generated assets")
    args.out.mkdir(parents=True, exist_ok=True)
    report=render_turbo(p,args.out,args.preview)
    provenance=report["media"]
    for scene in p["scenes"]:
        scene.pop("_renderAsset",None)
    (args.out/"storyboard.json").write_text(json.dumps(p,indent=2))
    (args.out/"quality.json").write_text(json.dumps({**report,"media":provenance},indent=2))
    print(json.dumps(report,indent=2))
    print("Review:",args.out/"film.mp4", flush=True)
    return 0 if report["passQA"] else 2


if __name__=="__main__":
    try:
        sys.exit(main())
    except ValueError as exc:
        print("Render stopped:",str(exc),file=sys.stderr)
        sys.exit(1)

