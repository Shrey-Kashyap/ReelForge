"""Synthesised score and effects, ducked under the voice. No samples, so no licensing."""
import numpy as np
from scipy.signal import butter, sosfilt

RATE = 24000


def _noise(n, low, high, rng):
    sos = butter(2, (low, high), "bandpass", fs=RATE, output="sos")
    return sosfilt(sos, rng.standard_normal(n))


def drone(n, rng, root=55.0):
    t = np.arange(n) / RATE
    x = sum(g * np.sin(2 * np.pi * root * m * t + rng.uniform(0, 6))
            for m, g in ((1, 1.0), (1.006, 0.8), (1.5, 0.35), (2.003, 0.22)))
    x *= 0.75 + 0.25 * np.sin(2 * np.pi * 0.11 * t)
    return 0.022 * x + 0.02 * _noise(n, 60, 420, rng)


def riser(seconds, rng):
    n = int(RATE * seconds)
    u = np.linspace(0, 1, n)
    sweep = np.sin(2 * np.pi * np.cumsum(120 + 900 * u ** 2) / RATE)
    return u ** 3 * (0.07 * sweep + 0.10 * _noise(n, 700, 5000, rng))


def impact(rng, seconds=1.6):
    t = np.arange(int(RATE * seconds)) / RATE
    body = np.sin(2 * np.pi * (44 * t + 2.2 * (1 - np.exp(-28 * t)))) * np.exp(-3.4 * t)
    click = _noise(len(t), 1200, 6000, rng) * np.exp(-60 * t)
    return 0.5 * body + 0.14 * click


def whoosh(rng, seconds=0.45):
    n = int(RATE * seconds)
    return 0.10 * np.sin(np.pi * np.linspace(0, 1, n)) ** 2 * _noise(n, 500, 3500, rng)


def add(bed, clip, at):
    start = max(0, int(at * RATE))
    skip = max(0, -int(at * RATE))
    end = min(len(bed), start + len(clip) - skip)
    if end > start:
        bed[start:end] += clip[skip:skip + end - start]


def envelope(voice, attack=0.02, release=0.28):
    """Block-wise follower, 10 ms blocks."""
    block = RATE // 100
    n = len(voice) // block + 1
    padded = np.pad(voice, (0, n * block - len(voice)))
    level = np.sqrt(np.mean(padded.reshape(n, block) ** 2, axis=1))
    out, y = np.empty(n), 0.0
    for i, x in enumerate(level):
        a = attack if x > y else release
        y += (x - y) * min(1.0, 0.01 / a)
        out[i] = y
    return np.repeat(out, block)[:len(voice)]


def mix(voice, cuts=(), reveals=(), seed=7):
    """Returns mono float audio the same length as voice."""
    rng = np.random.default_rng(seed)
    bed = drone(len(voice), rng)
    for t in cuts:
        add(bed, whoosh(rng), t - 0.22)
    hits = np.zeros(len(voice))
    for t in reveals:
        add(bed, riser(1.1, rng), t - 1.1)
        add(hits, impact(rng), t)
    duck = 1 - 0.55 * np.clip(envelope(voice) / 0.07, 0, 1)
    out = voice + bed * duck + hits * (0.45 + 0.55 * duck)
    fade = min(len(out), RATE // 2)
    out[-fade:] *= np.linspace(1, 0, fade)
    return (np.tanh(out * 1.1) / np.tanh(1.1) * 0.95).astype(np.float32)
