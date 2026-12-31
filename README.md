<p align="center"><img width="64" src="apps/web/public/mark.svg" alt="ReelForge"></p>

# ReelForge

**From an idea to an audience.** A single-owner studio for narrating, editing and rendering vertical films on your computer. Early developer release. Review every film before scheduling it.

[Science fiction sample](apps/web/public/signal.mp4) · [Software explainer](apps/web/public/echo.mp4) · [Run online](infrastructure/cloudflare/README.md) · [Limits and design](docs/design.md)

## How to use ReelForge independently

[**Manual and automated pipeline guide**](docs/how-to-use.md) — install, configure your own free-tier or local model, render manually, use Studio, set up recurring generation, and review output. No ChatGPT subscription required.

## From a prompt to a directed reel

Use **AI video** in Studio or run this after the local setup below.

```sh
python services/render-agent/direct.py --prompt "A lighthouse keeper notices the beam returning from an empty ocean" --genre "Fictional horror stories" --duration 35 --out out/lighthouse
```

Use a fresh output folder. The CLI defaults to AI video for --prompt. For animated stills set --media-mode "AI images" and RF_IMAGE_PROVIDER=comfyui. Studio uses the same rendering function. Procedural mode keeps the stock API route described below. Both routes require MoneyPrinterTurbo. Neither publishes automatically.

### Local setup for English directed reels

1. Install the ReelForge render requirements, FFmpeg, FFprobe, DejaVu fonts, SoX and uv. Use Python 3.12. Run [Ollama](https://github.com/ollama/ollama) and pull an instruction model. For example, run `ollama pull qwen2.5:7b` and export OLLAMA_MODEL=qwen2.5:7b. The planner writes a continuity guide, a spoken line, performance direction and camera action per shot.
2. Install [MoneyPrinterTurbo](https://github.com/harry0703/MoneyPrinterTurbo) at commit bcd9bdb78fa761ffbdb95edc864330a5a577e914. Set RF_MPT_HOME to its absolute checkout directory. Run uv sync --frozen there. Disable upstream cross-posting. Directed jobs call its CLI with local footage and a custom WAV. No stock keys or running Turbo API are needed in this mode.
3. Create a separate voice environment. Install PyTorch and torchaudio for your hardware, then the voice packages.

```sh
python -m venv .voice
.voice/bin/python -m pip install torch torchaudio
.voice/bin/python -m pip install -r services/render-agent/voice-requirements.txt
export RF_VOICE_PYTHON="$PWD/.voice/bin/python"
export RF_MPT_HOME="$HOME/MoneyPrinterTurbo"
export OLLAMA_MODEL=qwen2.5:7b
export RF_COMFY_VIDEO_WORKFLOW="$HOME/workflows/portrait-api.json"
```

4. Run [ComfyUI](https://github.com/Comfy-Org/ComfyUI) locally on port 8188. Provide your own trusted API-format text-to-video graph and licensed checkpoints. Use a graph with one MP4 output and 24 fps. Put {{PROMPT}} in the positive prompt and use {{SEED}}, {{WIDTH}}, {{HEIGHT}}, {{FRAMES}} as whole input values where supported. The adapter requests 576 by 1024 by default. The final 1080 by 1920 export does not add native detail. For stills set RF_COMFY_IMAGE_WORKFLOW to an image graph instead. No model weights or hardware-specific graph are bundled.
5. Run the command above from the repository root. The first run downloads model weights. GPU recommended. Keep the agent environment separate from the voice worker. The worker exits before ComfyUI is called.

[Qwen3-TTS](https://github.com/QwenLM/Qwen3-TTS) uses 1.7B CustomVoice with a single speaker (Ryan by default, RF_QWEN_SPEAKER to change). [faster-whisper](https://github.com/SYSTRAN/faster-whisper) small.en checks normalized words and supplies caption timing. One retry is allowed. Homophones and contractions can trigger false rejects. English only. Each scene's recorded length determines its shot request. A short clip, mismatched line or out-of-budget narration stops the job. No automatic paid fallback. The mix uses narration only. Music, uploaded assets and the legacy voice selector are outside this path.

Review film.mp4, quality.json, the caption files and plan.json. The plan and voice takes contain project text or audio. Keep them private. Automated checks test delivery properties, not visual continuity, emotion or factual truth. Manual review remains necessary. The Last Signal demo workflow uses bespoke animation and a smaller Qwen model. It is separate from this prompt runtime.

## Cinematic reels (no GPU)

Emotional voiceover with suspense pauses and reveals, colour grading, physics camera, sound design and large captions, over MoneyPrinterTurbo footage or your own clips. See [the cinematic guide](docs/cinematic.md).

## Stock reels with MoneyPrinterTurbo

The stock route in the direct CLI and connected Studio render agent requires [MoneyPrinterTurbo](https://github.com/harry0703/MoneyPrinterTurbo). Each film uses a single upstream job for stock footage, narration, transitions, subtitles and final assembly. ReelForge normalizes audio, exports 30 fps H.264/AAC, prepares caption and voice files, and checks delivery quality. No silent fallback. This section supersedes older provider instructions for these two entry points.

1. Install ReelForge dependencies and FFmpeg as described below. In a separate environment follow the [MoneyPrinterTurbo guide](https://github.com/harry0703/MoneyPrinterTurbo/blob/main/README-en.md). Configure Pexels or Pixabay and a working speech/subtitle provider, restrict API access locally, disable upstream cross-posting, and start its API with `uv run python main.py`. Check http://127.0.0.1:8080/docs.
2. In the ReelForge terminal set RF_MPT_API_KEY if authentication is enabled. Use RF_MPT_URL for a different loopback origin, RF_MPT_SOURCE for pexels or pixabay, RF_MPT_VOICE for a supported voice (default en-US-JennyNeural-Female), RF_MPT_TIMEOUT for polling (300 seconds by default). Keep credentials outside the repo.
3. Try a fictional space story with scene-specific search terms. No writing model is needed for this example.

```sh
python services/render-agent/direct.py --project examples/last-signal.json --out out/signal-review
```

Or configure the ReelForge writing model and use any of the 14 genres listed by `direct.py --help`.

```sh
python services/render-agent/direct.py --genre "Space and astronomy" --idea "What would sunset look like on Mars?" --duration 45 --out out/mars
```

Studio uses the project niche. Restart the connected local agent after configuration. The static website alone cannot render. AI images and AI video use the directed path above. This stock pipeline rejects uploads instead of silently dropping them. Voice is operator-controlled. Space, fictional horror and psychology use slower speech and five-second clip targets. Other genres use three-second targets. Written scenes can supply comma-separated stockTerms. Otherwise the search uses scene labels.

Check film.mp4 and quality.json for CLI jobs. Preview scales to 540x960 and final output to 1080x1920. Both incur an upstream job. Resolution does not ensure footage relevance or detail. Review captions, licensing, factual claims, transitions and narration before publication. Scripts and keywords may reach configured third parties. Provider limits or charges may apply. Check upstream tasks before retrying after a timeout.

Run `python services/render-agent/test_moneyprinter.py` for the offline HTTP fixture and media checks.

## Legacy standalone offline renderer (film.py only)

Use Linux or WSL with Python 3.12, FFmpeg 7 with ffprobe, libx264 and AAC, DejaVu fonts, curl and sha256sum. On Debian install ffmpeg, fonts-dejavu-core, libsndfile1, libgomp1 and python3-venv. Run from the repository root.

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r services/render-agent/requirements.txt
sh scripts/models.sh
python services/render-agent/film.py examples/signal.json out/first
```

Play **out/first/film.mp4**. The same folder contains the voice WAV, SRT, VTT and a JSON edit plan with checks. Add --preview for a smaller output. Edit the scene labels, narration and visuals in either example. The first download obtains approximately 338 MiB of Kokoro weights and voice data with pinned checksums. Written scenes run offline after installation. No API key, cloud subscription or GPU is required.

## Run the full studio locally

Install Node 24 and npm. From the activated environment run the following.

```sh
npm ci
npm run build
npm run setup
npm run dev
```

Open **http://127.0.0.1:8787**. Sign in with OWNER_KEY from the generated private .dev.vars file. In a second terminal activate the same virtual environment and run **npm run agent**. Keep both processes running. The app stores local D1 and R2 data under .wrangler. Local rendering does not need a Cloudflare account. For Linux Docker Engine the agent can instead run with **docker compose --env-file .dev.vars up --build**. The host-network configuration expects Linux and a local Worker or a trusted remote ORIGIN.

1. Click **Try demo** to explore Channel → Series → Studio → Review → Schedule → Analytics. Select a sample, edit its storyboard and download the script JSON and a calendar reminder. The player shows the original film. The demo never contacts YouTube, creates a publishing job or invents performance data.
2. As owner, choose **Series**. Pick a niche or write your own. Reusing a series name updates it. Leave the idea blank for written scripts.
3. In **Studio**, change the voice and captions. In **Assets**, record the source and license before uploading an image or short MP4. Select it from a scene menu. Clip audio is discarded.
4. Render a scene or preview, then open the job in **Calendar**. Inspect the film, voice, captions, timing and diagnostics. Edit the cut for another pass. Export 1080p when ready.
5. Download the MP4 for manual posting. For the optional YouTube path, connect in Settings and select the destination before rendering the full version. See the deployment guide for authorization, time zones and policy gates.

### Optional local writing model

Install Ollama separately, download a compatible local instruction model whose license you accept, and set OLLAMA_MODEL in the agent shell to its installed local name. Disable cloud inference in Ollama. Run its local server on 127.0.0.1:11434. The idea field requests a replacement storyboard, with two schema-validated attempts. Alternatively configure a JSON-capable OpenAI-compatible script endpoint in the manual guide. Blank it to preserve written scenes. Scene timing is derived from actual speech. The duration choice is a writing target. Review any claims against the source material yourself.

## Verification

```sh
npm test
python tests/unit/captions.py
python tests/unit/providers.py
python tests/video-quality/verify.py
python -m pip install playwright
python -m playwright install chromium
# Use an isolated local database with no competing agent or queued work
python tests/integration/pipeline.py
python tests/e2e/studio.py
npx wrangler deploy --dry-run
```

The integration test renders two scenes and checks byte-range playback and publication rejection. The browser test saves a Local demo series. Running the test requires a locally running Worker.

## License

MIT covers original source. Media, dependencies and model terms are documented in [assets/NOTICE.md](assets/NOTICE.md). ReelForge is a working title shared with unrelated software. No endorsement or trademark clearance is implied.
