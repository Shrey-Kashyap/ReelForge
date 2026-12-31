"""Cheap footage checks: too dark, flat, frozen, or a repeat of an earlier shot."""
import subprocess as sp

import numpy as np

W, H = 90, 160


def sample(path):
    """Up to 12 small grayscale frames, two per second."""
    raw = sp.run(["ffmpeg", "-nostdin", "-v", "error", "-protocol_whitelist", "file,pipe", "-i", str(path),
                  "-vf", f"fps=2,scale={W}:{H},format=gray", "-frames:v", "12", "-f", "rawvideo", "-"],
                 capture_output=True, check=True, timeout=120).stdout
    n = len(raw) // (W * H)
    if not n:
        raise ValueError("Footage has no decodable frames")
    return np.frombuffer(raw[: n * W * H], np.uint8).reshape(n, H, W).astype(np.float32)


def dhash(frame):
    """64-bit difference hash of one frame."""
    small = frame[: H // 8 * 8, : W // 9 * 9].reshape(8, H // 8, 9, W // 9).mean((1, 3))
    return small[:, 1:] > small[:, :-1]


def inspect(path):
    frames = sample(path)
    reasons = []
    if frames.mean() < 22:
        reasons.append("too dark")
    if frames.std(axis=(1, 2)).mean() < 14:
        reasons.append("flat")
    if len(frames) > 2 and np.abs(np.diff(frames, axis=0)).mean() < 0.6:
        reasons.append("frozen")
    return reasons, [dhash(f) for f in frames]


def repeats(a, b, max_bits=8):
    """True when most frames of a have a near twin in b."""
    close = sum(any(np.count_nonzero(x != y) <= max_bits for y in b) for x in a)
    return close > len(a) / 2
