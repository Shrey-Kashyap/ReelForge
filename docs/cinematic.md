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
