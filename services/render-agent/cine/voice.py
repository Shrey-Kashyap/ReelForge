"""Emotion arcs on top of Kokoro: per-phrase speed, pitch, gain and suspense pauses.

Write `|` inside a line to mark where the reveal starts:
    "Then it opened | its other eye."
"""
import re
import subprocess as sp
from dataclasses import dataclass

import numpy as np

RATE = 24000

# speed multiplier, pitch (semitones), gain (dB)
STYLES = {
    "hook": (1.04, 0.5, 1.0),
    "build": (1.00, 0.0, 0.0),
    "tension": (0.90, -1.0, -2.0),
    "whisper": (0.86, -1.5, -5.0),
    "surprise": (1.10, 2.2, 2.5),
    "calm": (0.88, -0.5, -1.0),
}
# Existing storyboard delivery names keep working.
ALIASES = {"Natural": "build", "Urgent": "tension", "Intimate": "whisper",
           "Reflective": "calm", "Wonder": "surprise"}


@dataclass(frozen=True)
class Phrase:
    text: str
    style: str
    pause: float  # silence before the phrase, seconds


def emotion_for(scene, index, total):
    name = scene.get("emotion") or ALIASES.get(scene.get("delivery"))
    if name:
        if name not in STYLES:
            raise ValueError(f"Unknown emotion {name!r}; choose from {sorted(STYLES)}")
        return name
    text = scene["text"].strip()
    if index == 0:
        return "hook"
    if text.endswith(("!", "?!")):
        return "surprise"
    if index == total - 1:
        return "calm"
    return "tension" if text.endswith(("...", "…")) or index >= total * 0.6 else "build"


def phrases(scene, index, total):
    """Split a line into breath groups. Text after `|` is delivered as the surprise."""
    emotion = emotion_for(scene, index, total)
    setup, bar, reveal = scene["text"].strip().partition("|")
    split = lambda s: [x.strip() for x in re.split(r"(?<=[,;:.!?…।])\s+", s.strip()) if x.strip()]
    result = []
    if bar and reveal.strip():
        lead = "tension" if emotion == "surprise" else emotion
        result += [Phrase(t, lead, 0.08) for t in split(setup)]
        for i, t in enumerate(split(reveal)):
            result.append(Phrase(t, "surprise", 0.45 if i == 0 else 0.08))
    else:
        result = [Phrase(t, emotion, 0.1) for t in split(setup)]
    if not result:
        raise ValueError("Empty narration line")
    return result


def trim(x, floor=0.008, pad=480):
    active = np.flatnonzero(np.abs(x) > floor)
    if not len(active):
        raise ValueError("Speech engine returned silence")
    return x[max(0, active[0] - pad): active[-1] + pad]


def pitch_shift(x, semitones):
    """Formant-preserving shift through FFmpeg's librubberband filter."""
    if abs(semitones) < 0.05:
        return x
    graph = f"rubberband=pitch={2 ** (semitones / 12):.6f}:formant=preserved:pitchq=quality"
    raw = sp.run(["ffmpeg", "-v", "error", "-f", "f32le", "-ar", str(RATE), "-ac", "1", "-i", "-",
                  "-af", graph, "-f", "f32le", "-"], input=x.astype("<f4").tobytes(),
                 capture_output=True, check=True, timeout=120).stdout
    y = np.frombuffer(raw, "<f4")
    return np.pad(y, (0, max(0, len(x) - len(y))))[:len(x)]


def level(x, gain_db, target_rms=0.11):
    rms = float(np.sqrt(np.mean(x * x)))
    y = x * (target_rms / max(rms, 1e-6)) * 10 ** (gain_db / 20)
    peak = float(np.max(np.abs(y)))
    return y * min(1.0, 0.97 / max(peak, 1e-6))


def word_spans(words, start, seconds):
    """Estimated timing: exact at phrase edges, proportional to word length inside."""
    weight = np.array([len(w) ** 0.7 + 0.6 for w in words], float)
    edges = start + seconds * np.concatenate([[0], np.cumsum(weight) / weight.sum()])
    return [(float(a), float(b), w) for a, b, w in zip(edges, edges[1:], words)]


def speak(scene, index, total, synth, speed=1.0):
    """synth(text, speed) -> float array at 24 kHz. Returns (audio, words, reveal_time)."""
    parts, words, cursor, reveal = [], [], 0.0, None
    for ph in phrases(scene, index, total):
        rate, semitones, gain = STYLES[ph.style]
        x = trim(np.asarray(synth(ph.text, min(1.5, max(0.6, speed * rate))), np.float32))
        x = level(pitch_shift(x, semitones), gain)
        gap = int(RATE * ph.pause)
        parts += [np.zeros(gap, np.float32), x.astype(np.float32)]
        cursor += gap / RATE
        if ph.style == "surprise" and reveal is None:
            reveal = cursor
        words += [(a, b, w, ph.style) for a, b, w in word_spans(ph.text.split(), cursor, len(x) / RATE)]
        cursor += len(x) / RATE
    return np.concatenate(parts), words, reveal


def kokoro_synth(voice, lang):
    from film import engine
    model = engine()

    def synth(text, speed):
        samples, sr = model.create(text, voice=voice, speed=speed, lang=lang)
        if sr != RATE:
            raise ValueError("Unexpected speech sample rate")
        return samples
    return synth
