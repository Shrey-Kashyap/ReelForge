"""English prompt -> directed voice takes -> timed visuals -> MoneyPrinterTurbo."""
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import uuid

import numpy as np

RATE = 24000
DIRECTIONS = {
    "Intimate": "Speak softly to one listener. Keep consonants clear.",
    "Urgent": "Build controlled tension. Short beats, crisp diction, no shouting.",
    "Reflective": "Slow down, let the meaning settle and land the last word gently.",
    "Wonder": "Sound genuinely surprised at the discovery. Lift the pitch, then soften.",
    "Natural": "Tell the story conversationally, with understated confidence.",
}


def verify(text, words, duration):
    # Only accept a one-to-one English alignment. Do not invent timestamps.
    normalize = lambda s: re.sub("[^a-z0-9]", "", s.lower())
    spoken = [w for w in words if normalize(w.word)]
    if not spoken or [normalize(w.word) for w in spoken] != [normalize(w) for w in text.split()]:
        return None
    ends = [float(w.start) for w in spoken] + [float(spoken[-1].end)]
    if not (0 <= ends[0] < ends[-1] <= duration + .05) or not all(
            a < b for a, b in zip(ends, ends[1:])):
        return None
    if any(b-a > 2.5 for a,b in zip(ends,ends[1:])):
        return None
    ends[-1] = min(ends[-1], duration)
    return ends if ends[-1] > ends[-2] else None


def voice_worker():
    import torch
    from scipy.signal import resample_poly
    import soundfile as sf
    from faster_whisper import WhisperModel
    from qwen_tts import Qwen3TTSModel
    scenes = json.load(sys.stdin)
    cuda = torch.cuda.is_available()
    tts = Qwen3TTSModel.from_pretrained("Qwen/Qwen3-TTS-12Hz-1.7B-CustomVoice",
        device_map="cuda:0" if cuda else "cpu",
        dtype=torch.float16 if cuda else torch.float32, attn_implementation="eager")
    asr = WhisperModel("small.en", device="cpu", compute_type="int8")
    for i, sc in enumerate(scenes):
        text = sc["text"].strip()
        for attempt in range(2):
            instruction = DIRECTIONS.get(sc.get("delivery"), DIRECTIONS["Natural"])
            if attempt:
                instruction += " Articulate each word evenly without extra sounds."
            audio, sr = tts.generate_custom_voice(text=text, language="English",
                speaker=os.getenv("RF_QWEN_SPEAKER","Ryan"), instruct=instruction,
                max_new_tokens=220)
            samples = np.asarray(audio[0], dtype=np.float32)
            if sr != RATE or not np.isfinite(samples).all() or not RATE*.45 <= len(samples) <= RATE*16:
                continue
            path = Path(f"take-{i}.wav")
            sf.write(path, samples, sr)
            segments, _ = asr.transcribe(resample_poly(samples, 2, 3), language="en", word_timestamps=True,
                                        condition_on_previous_text=False)
            times = verify(text, [w for s in segments for w in s.words or []], len(samples)/sr)
            if times:
                path.with_suffix(".json").write_text(json.dumps(times))
                break
        else:
            raise ValueError(f"Speech mismatch at scene {i+1}. Spell out numbers and simplify the line.")


def timeline(project, folder):
    import soundfile as sf
    from film import stamp
    samples, cues, frame = [], [], 0
    for i, sc in enumerate(project["scenes"]):
        path = folder / f"take-{i}.wav"
        take, sr = sf.read(path)
        if sr != RATE or take.ndim != 1:
            raise ValueError("Unexpected voice format")
        pause = {"Urgent":.16,"Reflective":.52,"Wonder":.4}.get(sc.get("delivery"),.28)
        count = int(np.ceil((len(take)+pause*sr)/800))
        samples.append(np.pad(take, (0,count*800-len(take))))
        words = sc["text"].split()
        times = [frame/30+x for x in json.loads(path.with_suffix(".json").read_text())]
        chunks = []
        for j in range(0,len(words),3):
            k = min(j+3,len(words))
            chunks.append((times[j],times[k],j,words[j:k]))
            cues.append(f"{stamp(times[j])} --> {stamp(times[k])}\n{' '.join(words[j:k])}\n")
        sc.update(words=times, chunks=chunks, start=frame/30, end=(frame+count)/30, frames=count)
        frame += count
    sf.write(folder/"voice.wav", np.concatenate(samples), RATE)
    (folder/"film.vtt").write_text("WEBVTT\n\n"+"\n".join(cues))
    (folder/"film.srt").write_text("\n".join(f"{i+1}\n"+c.replace(".",",",2) for i,c in enumerate(cues)))
    return frame/30


def render(project, folder, preview, progress):
    from providers import generate_media, workflow_bytes, validate_clip
    from cinematic import frames
    from film import validate
    root = Path(os.environ.get("RF_MPT_HOME","")).resolve()
    if not (root/"cli.py").is_file() or not shutil.which("uv"):
        raise ValueError("Set RF_MPT_HOME to a MoneyPrinterTurbo checkout and install uv")
    mode = project["mediaMode"]
    if mode == "AI video" or os.getenv("RF_IMAGE_PROVIDER") == "comfyui":
        workflow_bytes(mode)
    elif os.getenv("RF_IMAGE_PROVIDER") != "cloudflare":
        raise ValueError("Choose comfyui or cloudflare in RF_IMAGE_PROVIDER")
    folder = folder.resolve()
    (folder/"plan.json").write_text(json.dumps(project,indent=2))
    progress("Narration")
    # Isolate model dependencies and release GPU memory before visual generation.
    try:
        subprocess.run([os.getenv("RF_VOICE_PYTHON", sys.executable), str(Path(__file__).resolve())],
            cwd=folder,input=json.dumps(project["scenes"]).encode(),check=True,timeout=3600)
    except (OSError,subprocess.SubprocessError) as e:
        raise ValueError("Voice generation or transcript verification failed. Check the voice worker log.") from e
    seconds = timeline(project,folder)
    if not project["duration"]*.8 <= seconds <= project["duration"]*1.2:
        raise ValueError("Speech outside requested duration tolerance. Adjust narration before generating shots.")
    media = {}
    provenance = generate_media(project,media,folder)
    if mode == "AI video":
        for sc in project["scenes"]:
            if validate_clip(media[sc["_renderAsset"]]) < sc["frames"]/30 * .8:
                raise ValueError("Generated clip too short. Review the ComfyUI frame count and FPS.")
    progress("Rendering")
    w,h = (540,960) if preview else (1080,1920)
    motion = folder/"motion.mp4"
    with subprocess.Popen(["ffmpeg","-v","error","-y","-f","rawvideo","-pix_fmt","rgb24",
        "-s",f"{w}x{h}","-r","30","-i","-","-an","-c:v","libx264","-preset","veryfast",
        "-crf","16","-pix_fmt","yuv420p",str(motion)],stdin=subprocess.PIPE) as enc:
        for buf in frames(project,w,media):
            enc.stdin.write(buf)
        enc.stdin.close()
        if enc.wait():
            raise ValueError("Motion encoding failed")
    ident = str(uuid.uuid4())
    subprocess.run(["uv","run","--frozen","python","cli.py","--task-id",ident,
        "--video-subject","ReelForge","--video-script","ReelForge directed narration",
        "--video-source","local","--video-materials",str(motion),
        "--custom-audio-file",str(folder/"voice.wav"),"--video-aspect","9:16",
        "--video-clip-duration","90","--video-concat-mode","sequential",
        "--no-subtitle-enabled","--bgm-type","none"],cwd=root,check=True,timeout=1800)
    films = list((root/"storage"/"tasks"/ident).glob("final-*.mp4"))
    if len(films)!=1:
        raise ValueError("Expected one MoneyPrinterTurbo film for this job")
    movie = folder/"film.mp4"
    subprocess.run(["ffmpeg","-v","error","-y","-i",str(films[0]),"-map","0:v:0","-map","0:a:0",
        "-vf",f"scale={w}:{h},fps=30","-c:v","libx264","-crf","17","-preset","fast",
        "-pix_fmt","yuv420p","-af","loudnorm=I=-15:TP=-2:LRA=7","-ar","48000",
        "-c:a","aac","-b:a","192k","-movflags","+faststart",str(movie)],check=True,timeout=600)
    progress("Quality Check")
    report = validate(movie)
    report["checks"].update(transcript=True, captions=abs(report["seconds"]-seconds)<.25,
                            storyDuration=abs(report["seconds"]-project["duration"])<=project["duration"]*.2)
    report.update(passQA=all(report["checks"].values()),media=provenance,
                  renderer="MoneyPrinterTurbo", narration="Qwen3-TTS 1.7B", alignment="faster-whisper small.en")
    (folder/"film.json").write_text(json.dumps(dict(project=project,report=report),indent=2))
    return report


if __name__ == "__main__":
    voice_worker()
