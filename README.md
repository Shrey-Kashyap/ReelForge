<p align="center"><img width="64" src="apps/web/public/mark.svg" alt="ReelForge"></p>

# ReelForge

**From an idea to an audience.** A single-owner studio for narrating, editing and rendering vertical films on your computer. Early developer release. Review every film before scheduling it.

[Science fiction sample](apps/web/public/signal.mp4) · [Software explainer](apps/web/public/echo.mp4) · [Run online](infrastructure/cloudflare/README.md) · [Limits and design](docs/design.md)

## How to use ReelForge independently

[**Manual and automated pipeline guide**](docs/how-to-use.md) — install, configure your own free-tier or local model, render manually, use Studio, set up recurring generation, and review output. No ChatGPT subscription required.

Cinematic modes: AI images (Cloudflare FLUX or local ComfyUI), AI video (operator-configured ComfyUI MP4 workflow), and offline procedural graphics. Configure an authorized writing model and optionally a compatible speech server. The pipeline plans connected scenes, generates missing assets, narrates, edits and saves a reviewable MP4.

After installing and configuring an image provider:

```sh
python services/render-agent/direct.py --project examples/future.json --out out/future-preview --preview
python services/render-agent/direct.py --project examples/future.json --out out/future-final
```

With a writing model configured, generate a new story:

```sh
python services/render-agent/direct.py --idea "A letter arrives from tomorrow" --media-mode "AI images" --duration 45 --out out/tomorrow
```

AI image animation is not native motion video. Actual motion requires a video model and compatible hardware. Always review the result.

## Render a first film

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
