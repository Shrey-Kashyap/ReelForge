"""Matrix colour grading: lift/gamma/gain + 3x3 colour matrix baked into a 3D LUT."""
from functools import lru_cache

import numpy as np
from PIL import Image, ImageFilter

LUMA = np.array([0.2126, 0.7152, 0.0722])

# matrix, shadow tint, highlight tint, contrast, saturation
LOOKS = {
    "teal_orange": ([[1.08, -0.04, -0.04], [-0.02, 1.02, 0.00], [-0.06, 0.02, 1.04]],
                    (-0.025, 0.012, 0.040), (0.045, 0.012, -0.035), 0.55, 1.08),
    "noir_cold":   ([[0.94, 0.04, 0.02], [0.02, 0.97, 0.01], [0.02, 0.06, 1.05]],
                    (-0.012, 0.000, 0.030), (-0.010, 0.005, 0.020), 0.75, 0.62),
    "warm_memory": ([[1.07, 0.03, -0.02], [0.01, 1.00, -0.01], [-0.04, 0.00, 0.93]],
                    (0.020, 0.004, -0.012), (0.035, 0.018, -0.020), 0.35, 0.94),
}


@lru_cache(maxsize=8)
def lut(look, size=33):
    if look not in LOOKS:
        raise ValueError(f"Unknown look {look!r}; choose from {sorted(LOOKS)}")
    matrix, shadow, high, contrast, saturation = LOOKS[look]
    matrix = np.array(matrix)

    def apply(r, g, b):
        rgb = matrix @ np.array([r, g, b])
        rgb = np.clip(rgb, 0, 1)
        rgb = rgb + contrast * (rgb * rgb * (3 - 2 * rgb) - rgb)  # filmic S-curve
        y = float(LUMA @ rgb)
        rgb = y + (rgb - y) * saturation
        rgb = rgb + np.array(shadow) * (1 - y) ** 2 + np.array(high) * y ** 2
        return tuple(np.clip(rgb, 0, 1))

    return ImageFilter.Color3DLUT.generate(size, apply)


@lru_cache(maxsize=4)
def vignette(width, height, strength=0.55):
    y, x = np.mgrid[-1:1:height * 1j, -1:1:width * 1j]
    falloff = 1 - strength * np.clip((x * x * 0.55 + y * y * 0.55) - 0.12, 0, 1)
    return falloff.astype(np.float32)[..., None]


def bloom(im, amount=0.35):
    """Glow around highlights, computed at quarter resolution."""
    small = im.resize((im.width // 4, im.height // 4), Image.Resampling.BILINEAR)
    bright = small.point(lambda v: max(0, v - 170) * 3)
    glow = bright.filter(ImageFilter.GaussianBlur(small.width // 28)).resize(im.size, Image.Resampling.BILINEAR)
    a, b = np.asarray(im, np.float32), np.asarray(glow, np.float32) * amount
    return Image.fromarray((255 - (255 - a) * (255 - b) / 255).clip(0, 255).astype(np.uint8))


def finish(im, look, rng, grain=3.5, flash=0.0):
    out = bloom(im.filter(lut(look)))
    a = np.asarray(out, np.float32) * vignette(*out.size)
    noise = rng.standard_normal((out.height // 2, out.width // 2), dtype=np.float32)
    a += noise.repeat(2, 0).repeat(2, 1)[: out.height, : out.width, None] * grain
    if flash:
        a += (255 - a) * flash
    return Image.fromarray(a.clip(0, 255).astype(np.uint8))
