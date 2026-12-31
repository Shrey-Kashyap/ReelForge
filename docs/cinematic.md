# Cinematic engine

Runs on CPU: Kokoro speech, FFmpeg (with librubberband), Pillow, NumPy and SciPy. No GPU.

## Setup

```sh
python -m pip install -r services/render-agent/requirements.txt
sh scripts/models.sh
sudo apt-get install fonts-dejavu-core fonts-noto-core   # noto is for Hindi captions
```

Check the machine, including on Windows, with `python scripts/doctor.py`. Windows is not yet tested end to end.

## Render

```sh
# Try it offline with generated space plates
python services/render-agent/reel.py examples/cinematic/blink.json out/blink --footage procedural
# MoneyPrinterTurbo stock footage (start its API first, see README)
python services/render-agent/reel.py examples/cinematic/blink.json out/blink-stock --footage mpt
# Your own images or clips: give every scene a "media" path relative to the JSON file
python services/render-agent/reel.py my-reel.json out/mine
```

Studio and `direct.py` stock jobs use this engine when `RF_ENGINE=cinematic` is set.

## Acting shots (image-to-video, needs a GPU)

Stock footage cannot make your own character turn her head. `--footage comfy` asks a local [ComfyUI](https://github.com/Comfy-Org/ComfyUI) to animate a reference image. ComfyUI's guide says [Wan 2.2 5B](https://docs.comfy.org/tutorials/video/wan/wan2_2) should fit on 8 GB of VRAM with its native offloading.

1. Load the Wan 2.2 5B image-to-video template in ComfyUI and check it renders.
2. Set the LoadImage value to `{{IMAGE}}`, the positive prompt to `{{PROMPT}}`, and width, height, length and seed to `{{WIDTH}}`, `{{HEIGHT}}`, `{{FRAMES}}`, `{{SEED}}`.
3. Export in API format with an MP4 output, then `export RF_COMFY_I2V_WORKFLOW=/path/i2v.json`. For scenes without a reference, set `RF_COMFY_VIDEO_WORKFLOW` to a text-to-video export.

```json
{"characters": {"maa": {"image": "maa.png", "look": "woman, 50s, green cotton sari"}},
 "scenes": [{"text": "मिल गई ना, | माँ?", "character": "maa",
             "action": "she slowly turns her head toward the camera"}]}
```

Reusing one reference image and seed per character helps consistency but does not guarantee the same face. `RF_COMFY_SECONDS` (default 5) caps clip length; a shorter clip holds its last frame. This mode is tested against a stub, not a real ComfyUI or model. Clips made elsewhere, including Blender renders, work as a scene's `media`.

## Fixing one shot

With `--footage mpt`, dark, flat, frozen or repeated clips get one retake and are listed under `warnings` in `film.json` if still weak. To replace a shot you dislike, add `--redo 3` (scene number). Each fetch counts against the daily limit, and MoneyPrinterTurbo may return the same footage again. Scoring does not judge whether a clip matches the story.

## Writing a reel

| Field | Meaning |
| --- | --- |
| `text` | The line. Put `\|` where the reveal starts: suspense pause, voice lifts, camera hit, boom, flash. |
| `emotion` | `hook`, `build`, `tension`, `whisper`, `surprise`, `calm` |
| `stockTerms` | Comma-separated search words for this shot |
| `ambience` | `wind`, `rain`, `heartbeat` for this scene |
| `move` | `push`, `pull`, `left`, `right`, `rise` |
| `look` (top level) | `teal_orange`, `noir_cold`, `warm_memory` |
| `lang`, `speaker` | `en-us` / `am_michael`, or `hi` / `hm_omega`. Hindi is detected from Devanagari text, including written Studio scenes |

One reveal per reel, or two, lands harder than one in every line.

## Under the hood

Shots render in separate processes and are cached by a hash of their inputs, so editing one line re-renders only what changed. Stock footage is fetched three jobs at a time.

## Limits

- The emotion is shaped by speed, pitch, loudness and pauses. It is not an acted performance.
- Caption word timing is estimated inside each phrase, not force-aligned.
- `--footage mpt` uses one MoneyPrinterTurbo job per scene. The default daily limit is 12; raise it with `RF_MEDIA_DAILY_LIMIT`.
- The stock path is tested against a stub, not a live MoneyPrinterTurbo server.
- Review footage relevance, licences and the final film before posting. Nothing publishes automatically.
