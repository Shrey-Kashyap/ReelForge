"""Small physics engine for the virtual camera: springs, handheld noise, drifting dust."""
import math

import numpy as np
from PIL import Image

FPS = 30


def spring(t, stiffness=190.0, damping=14.0):
    """Unit-step response of a damped spring (mass 1): 0 at t=0, settles at 1."""
    if t <= 0:
        return 0.0
    w0 = math.sqrt(stiffness)
    z = damping / (2 * w0)
    if z >= 1:
        return 1 - math.exp(-w0 * t) * (1 + w0 * t)
    wd = w0 * math.sqrt(1 - z * z)
    return 1 - math.exp(-z * w0 * t) * (math.cos(wd * t) + z * w0 / wd * math.sin(wd * t))


def impulse(t, frequency=9.0, decay=7.0):
    """Decaying oscillation after a hit."""
    return 0.0 if t < 0 else math.exp(-decay * t) * math.sin(2 * math.pi * frequency * t)


class Camera:
    MOVES = ("push", "pull", "left", "right", "rise")

    def __init__(self, move, seconds, seed, hit=None, energy=1.0):
        if move not in self.MOVES:
            raise ValueError(f"Unknown camera move {move!r}")
        self.move, self.seconds, self.hit, self.energy = move, max(seconds, 1 / FPS), hit, energy
        rng = np.random.default_rng(seed)
        self.phase = rng.uniform(0, 2 * math.pi, 6)

    def pose(self, t):
        """(zoom, x offset, y offset, roll degrees); offsets are fractions of the frame."""
        u = min(1.0, t / self.seconds)
        e = u * u * (3 - 2 * u)
        zoom, x, y = 1.10, 0.0, 0.0
        if self.move == "push":
            zoom = 1.06 + 0.14 * e
        elif self.move == "pull":
            zoom = 1.20 - 0.14 * e
        elif self.move == "left":
            zoom, x = 1.16, 0.06 * (1 - 2 * e)
        elif self.move == "right":
            zoom, x = 1.16, -0.06 * (1 - 2 * e)
        else:
            zoom, y = 1.16, 0.05 * (1 - 2 * e)
        p, k = self.phase, 0.0022 * self.energy
        x += k * (math.sin(2.1 * t + p[0]) + 0.5 * math.sin(5.3 * t + p[1]))
        y += k * (math.sin(1.7 * t + p[2]) + 0.5 * math.sin(4.6 * t + p[3]))
        roll = 0.18 * self.energy * math.sin(0.9 * t + p[4])
        if self.hit is not None and t >= self.hit:
            dt = t - self.hit
            zoom += 0.11 * spring(dt) * math.exp(-1.2 * dt)
            x += 0.016 * impulse(dt)
            y += 0.011 * impulse(dt, 11.0)
        return zoom, x, y, roll

    def frame(self, source, t, width, height):
        """Sample the source with one sub-pixel affine transform (no integer-step judder)."""
        zoom, x, y, roll = self.pose(t)
        scale = min(source.width / width, source.height / height) / zoom
        a = math.radians(roll)
        ca, sa = math.cos(a) * scale, math.sin(a) * scale
        cx = source.width / 2 + x * source.width / zoom
        cy = source.height / 2 + y * source.height / zoom
        matrix = (ca, -sa, cx - ca * width / 2 + sa * height / 2,
                  sa, ca, cy - sa * width / 2 - ca * height / 2)
        return source.transform((width, height), Image.Transform.AFFINE, matrix, Image.Resampling.BICUBIC)


class Dust:
    """Motes with buoyancy, drag-limited drift and wrap-around, computed in closed form."""

    def __init__(self, seed, count=90):
        rng = np.random.default_rng(seed)
        self.pos = rng.random((count, 2))
        self.depth = rng.uniform(0.25, 1.0, count)
        self.vel = np.column_stack([rng.normal(0, 0.012, count), -rng.uniform(0.008, 0.04, count)])
        self.phase = rng.uniform(0, 2 * math.pi, count)

    def positions(self, t):
        p = self.pos + self.vel * (self.depth[:, None] * t)
        p[:, 0] += 0.006 * np.sin(1.3 * t + self.phase)
        return p % 1.0

    def draw(self, draw, t, width, height):
        for (x, y), z in zip(self.positions(t), self.depth):
            r = width * 0.0022 * z
            px, py = x * width, y * height
            draw.ellipse((px - r, py - r, px + r, py + r), fill=(255, 236, 205, int(35 + 85 * z)))
