# How to use ReelForge independently

The Python render agent runs on your computer or trusted server, and the local or hosted Worker supplies the Studio and scheduling. No ChatGPT subscription, browser session or assistant is required. The public static demo is a walkthrough, not a live inference service.

## 1. Select a generation route

| Mode | Result | Requirements |
| --- | --- | --- |
| Procedural | Offline animated graphics | CPU, no API |
| AI images | Generated photographic shots, native-size edit, eased camera motion, crossfades | Cloudflare FLUX or ComfyUI image workflow |
| AI video | Real model-generated motion clips, edited against narration | ComfyUI MP4 workflow, suitable GPU |
| Narration | Local Kokoro or compatible speech API | CPU or authorized speech provider |

Image animation is not equivalent to native video. A shared seed and visual bible aid, but do not guarantee, character continuity. For cinematic storytelling start at 45 seconds, with a hook, escalating events, a reveal and payoff. Review the actual moving film, not just numerical quality checks.

## 2. Install (Windows: use WSL Ubuntu; or Linux)

Install Git, Node 24, Python 3.12 with venv, FFmpeg with libx264/AAC, DejaVu fonts and audio libraries.

```bash
sudo apt-get update
sudo apt-get install -y ffmpeg fonts-dejavu-core libsndfile1 libgomp1 curl
git clone https://github.com/Shrey-Kashyap/ReelForge.git
cd ReelForge
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r services/render-agent/requirements.txt
sh scripts/models.sh
npm ci
npm run build
npm run setup
```

Kokoro downloads about 338 MiB once. Keep `.dev.vars`, provider tokens, model files and private media off GitHub. Run commands from the repo root.

## 3. Configure your chosen model providers

These settings are for the **render-agent shell only**, not the public Worker, browser or source files. Do not paste consumer ChatGPT session cookies into any system. Provider APIs must be authorized for your use.

### A. Cloudflare: one token for images and optional writing

Dashboard → AI / Workers AI → Use REST API → create a Workers AI token scoped to your account (Workers AI Read and Edit permissions). Copy the account ID. [Official REST setup](https://developers.cloudflare.com/workers-ai/get-started/rest-api/).

```bash
read -rp 'Cloudflare account ID: ' RF_CF_ACCOUNT_ID
read -rsp 'Workers AI token: ' RF_CF_API_TOKEN; echo
export RF_CF_ACCOUNT_ID RF_CF_API_TOKEN
export RF_IMAGE_PROVIDER=cloudflare
export RF_CF_STEPS=4
export RF_MEDIA_MAX_SHOTS=8
export RF_MEDIA_DAILY_LIMIT=12

# Optional script generation via the same token:
export RF_SCRIPT_PROVIDER=openai-compatible
export RF_SCRIPT_API_BASE="https://api.cloudflare.com/client/v4/accounts/${RF_CF_ACCOUNT_ID}/ai/v1"
export RF_SCRIPT_API_KEY="$RF_CF_API_TOKEN"
export RF_SCRIPT_MODEL="@cf/google/gemma-4-26b-a4b-it"
```

Images use [FLUX.1 schnell](https://developers.cloudflare.com/workers-ai/models/flux-1-schnell/). The script example uses the [compatible chat API](https://developers.cloudflare.com/workers-ai/configuration/open-ai-compatibility/); verify JSON-mode support and access for the chosen model. Cloudflare currently offers 10,000 shared Neurons/day free; some models require payment and paid plans can bill excess usage. Consult [current pricing](https://developers.cloudflare.com/workers-ai/platform/pricing/) and dashboard usage. The agent's 12-shot cap counts requests, including failures, per provider/cache/UTC day: it is not a billing guarantee. Never bypass provider caps. No automatic provider fallback.

### B. Other writing providers

- Local Ollama: install [Ollama](https://github.com/ollama/ollama), pull an instruction model suitable for your RAM, disable cloud inference, run its loopback server on 127.0.0.1:11434. Set `RF_SCRIPT_PROVIDER=ollama` and `OLLAMA_MODEL` to the installed model name.
- OpenAI-compatible authorized service (free API, local model server or your own proxy): set `RF_SCRIPT_PROVIDER=openai-compatible`, `RF_SCRIPT_API_BASE` (usually ends /v1), `RF_SCRIPT_MODEL`, and `RF_SCRIPT_API_KEY` if required. For example, `http://127.0.0.1:3001/v1` only if your local service actually exposes that API. Use a JSON-object-capable model. Hosted endpoints need HTTPS.
- Without a script model: clear the idea field and write scenes, or use the included project below.

### C. Local ComfyUI for AI images

Install [ComfyUI](https://github.com/Comfy-Org/ComfyUI) on the render-agent machine and bind to loopback 127.0.0.1:8188. Download a licensed image model. The included `workflows/sdxl-image.json` expects `sd_xl_base_1.0.safetensors` under ComfyUI checkpoints; choose an appropriate exported workflow for other architectures.

```bash
export RF_IMAGE_PROVIDER=comfyui
export RF_COMFY_URL=http://127.0.0.1:8188
export RF_COMFY_IMAGE_WORKFLOW="$PWD/workflows/sdxl-image.json"
```

Test the chosen model in ComfyUI first. Review model licensing; install only trusted nodes. No model files included.

### D. Actual motion video with ComfyUI

Select a text-to-video workflow from the ComfyUI template library, for example [Wan](https://github.com/Wan-Video/Wan2.1) or [LTX Video](https://github.com/Lightricks/ComfyUI-LTXVideo). Models differ significantly in GPU RAM, disk and compute needs. A CPU laptop may not be practical.

1. Install the appropriate model and verify a short vertical video exports to **MP4** in the local output directory.
2. Export the working graph via File → Export (API). This is different from the visual workflow format.
3. In the exported JSON replace the positive prompt text with `{{PROMPT}}`. Optional whole-string placeholders: `{{SEED}}`, `{{WIDTH}}` (576), `{{HEIGHT}}` (1024), `{{SECONDS}}` (estimated 3–12), `{{FRAMES}}` (24 fps × seconds + 1). Keep fixed compatible size/length where your model needs different constraints. The agent only substitutes these values into your operator-owned graph.
4. Keep ComfyUI running.

```bash
export RF_COMFY_URL=http://127.0.0.1:8188
export RF_COMFY_VIDEO_WORKFLOW="/absolute/path/to/my-video-api.json"
export RF_COMFY_TIMEOUT=900
# Optional: RF_COMFY_OUTPUT_NODE=the node ID which saves the MP4
```

Choose AI video in Studio or CLI. Each missing scene generates an MP4, which is decoded and retimed (not looped). The agent stops if the clip is too short. This adapter initially targets text-to-video; reference-conditioned image-to-video and persistent identity require additional workflow integration. An SDXL image graph cannot generate video.

### E. More expressive narration

Kokoro is local by default; cinematic scenes vary tempo and pause by selected delivery (Natural, Urgent, Intimate, Reflective, Wonder). It is not a full acting model.

A promising expressive local model is [Qwen3-TTS CustomVoice](https://github.com/QwenLM/Qwen3-TTS), served through a compatible endpoint (see [vLLM-Omni integration example](https://github.com/huggingface/speech-to-speech/blob/main/docs/openai-compatible-tts.md)). It needs its own installation, compatible hardware, and a tested preset voice. Not bundled or live-qualified.

For richer speech, connect any authorized server implementing POST /audio/speech with model, voice, input, speed, response_format=wav. Use a voice you have rights to. This is optional and never falls back silently.

```bash
export RF_TTS_PROVIDER=openai-compatible
export RF_TTS_API_BASE="http://127.0.0.1:8000/v1"
export RF_TTS_MODEL="your-model"
export RF_TTS_VOICE="your-voice"
# Set RF_TTS_API_KEY securely only if needed.
# Only when your selected server supports style instructions:
export RF_TTS_SUPPORTS_INSTRUCTIONS=yes
```

Unset or set RF_TTS_PROVIDER=kokoro to return to local narration. External narration applies in AI media modes.

## 4. Generate a film without a website or assistant

The prewritten film below needs an image provider, not a script model.

```bash
source .venv/bin/activate
python services/render-agent/direct.py --project examples/future.json --out out/future-preview --preview
python services/render-agent/direct.py --project examples/future.json --out out/future-final
```

Or configure a writing model and make a new story:

```bash
python services/render-agent/direct.py \
  --idea "A passenger finds a letter dated one year in the future" \
  --duration 45 --media-mode "AI images" --out out/train-story
```

For actual native motion, select `--media-mode "AI video"` after configuring the video workflow. To customize a written project, edit its JSON scenes: text, label, visual, prompt, motion, delivery and common continuity bible. Use a new output folder every run. Identical generated media requests use the private cache. AI-written scripts may change on a new run; to preserve a draft use its generated storyboard.json with idea cleared.

Outputs: film.mp4, voice.wav, SRT/VTT, film.json, storyboard.json, quality.json. Exit code 2 means the completed file failed a QA check and needs review. CLI never publishes.

## 5. Studio and recurring generation

Terminal A:
```bash
source .venv/bin/activate
npm run dev
```

Terminal B (configure provider environment from step 3 in this shell first):
```bash
source .venv/bin/activate
npm run agent
```

Go to http://127.0.0.1:8787 and sign in with OWNER_KEY from local .dev.vars.

- **Studio:** select Scene media, style and voice. Enter an idea or your own scenes. For written AI scenes fill in continuity, shot prompts, motion and delivery. Owner-uploaded images or video override generated media for that scene.
- **Preview:** render; inspect the film, subtitles, provenance and QA in Calendar/Review. Refine shots before 1080p export.
- **Series:** set recurring idea, genre, AI mode, target duration (45s suggested), frequency, time and zone. Keep the render agent and Worker online. Hosted scheduling requires the full Worker with D1/R2, not the static demo. See [deployment](../infrastructure/cloudflare/README.md).
- **Review:** download the final MP4. YouTube publication remains individually approval-gated.

For a production Worker run the agent on a trusted machine using authenticated HTTPS. Its CPU/GPU work does not execute in the Worker itself. The current Docker defaults to procedural mode; configure provider variables and mount a writable cache and workflow files explicitly before using cinematic mode in the container. Local shell setup is the easiest path.

## 6. Troubleshooting and release quality

- Model or provider unavailable: configure the chosen endpoint; never switch to an unapproved model or paid tier automatically.
- 429/403: check token permission, plan, availability and per-day usage; avoid blind retries.
- ComfyUI timeout: inspect the local queue before resubmitting. For short clips configure longer duration or split the narration.
- Inconsistent people: strengthen continuity prompts or use owner-owned images and clips. Real identity consistency and lip sync require separate workflows.
- Monotonous voices: change delivery and voice, or use an expressive compatible speech model; do not treat speed changes as acting.
- Protect private media under out/media-cache; monitor disk and remove old media files. Do not delete the quota ledger to bypass limits.
- Before everyday production, render a 30–60s story AND a sourced explainer with your chosen real models. Review hook/payoff, character continuity, intelligibility, captions and factual accuracy, then playback and codec, motion, A/V sync, sound level. Test credential failure, quota exhaustion and cache reuse. The current provider tests use mocked APIs and cannot establish actual model-specific cinematic quality. Human approval before publication is required.
