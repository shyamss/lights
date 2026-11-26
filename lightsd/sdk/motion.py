"""Shape, motion and randomness helpers for animations."""
from __future__ import annotations

import math
import random as _random


def wave(x: float, freq: float = 1.0, phase: float = 0.0) -> float:
    """Smooth sine wave mapped to 0..1. x and phase in cycles."""
    return 0.5 + 0.5 * math.sin(2 * math.pi * (x * freq + phase))


def triangle(x: float) -> float:
    """Triangle wave 0..1..0 over one cycle of x."""
    x = x % 1.0
    return 2 * x if x < 0.5 else 2 * (1 - x)


def saw(x: float) -> float:
    """Sawtooth 0..1 over one cycle of x."""
    return x % 1.0


def pulse(x: float, width: float = 0.5) -> float:
    """Square wave: 1 for the first `width` of each cycle, else 0."""
    return 1.0 if (x % 1.0) < width else 0.0


def ease_in(t: float) -> float:
    t = max(0.0, min(1.0, t))
    return t * t


def ease_out(t: float) -> float:
    t = max(0.0, min(1.0, t))
    return 1 - (1 - t) * (1 - t)


def ease_in_out(t: float) -> float:
    t = max(0.0, min(1.0, t))
    return 3 * t * t - 2 * t * t * t


def lerp(a: float, b: float, t: float) -> float:
    return a + (b - a) * t


def clamp(v: float, lo: float = 0.0, hi: float = 1.0) -> float:
    return lo if v < lo else hi if v > hi else v


def _hash(i: int, j: int = 0) -> float:
    h = (i * 374761393 + j * 668265263) & 0xFFFFFFFF
    h = ((h ^ (h >> 13)) * 1274126177) & 0xFFFFFFFF
    return ((h ^ (h >> 16)) & 0xFFFF) / 65535.0


def noise(x: float, y: float = 0.0) -> float:
    """Smooth 2D value noise in 0..1. Use (pixel_position, time) for organic motion."""
    xi, yi = math.floor(x), math.floor(y)
    xf, yf = x - xi, y - yi
    u, v = ease_in_out(xf), ease_in_out(yf)
    a = _hash(xi, yi)
    b = _hash(xi + 1, yi)
    c = _hash(xi, yi + 1)
    d = _hash(xi + 1, yi + 1)
    return lerp(lerp(a, b, u), lerp(c, d, u), v)


def gradient(n: int, c1: tuple, c2: tuple) -> list:
    """n pixels fading linearly from c1 to c2."""
    if n <= 1:
        return [c1] * n
    out = []
    for i in range(n):
        t = i / (n - 1)
        out.append(tuple(int(c1[k] + (c2[k] - c1[k]) * t + 0.5) for k in range(3)))
    return out


def mirror(pixels: list) -> list:
    """Reflect the first half onto the second half (symmetric effects)."""
    n = len(pixels)
    half = pixels[: (n + 1) // 2]
    return half + half[: n // 2][::-1]


class Trail:
    """Persistent pixel buffer that fades each frame: comets, sparks, afterglow.

    Create once in setup() or lazily, then each frame: trail.fade(0.9); trail.set(i, color); return trail.pixels()
    """

    def __init__(self, n: int):
        self.buf = [[0.0, 0.0, 0.0] for _ in range(n)]

    def fade(self, keep: float = 0.9):
        """Multiply every pixel by keep (0..1)."""
        for p in self.buf:
            p[0] *= keep
            p[1] *= keep
            p[2] *= keep

    def set(self, i: int, color: tuple):
        if 0 <= i < len(self.buf):
            self.buf[i] = [float(color[0]), float(color[1]), float(color[2])]

    def add(self, i: int, color: tuple):
        if 0 <= i < len(self.buf):
            p = self.buf[i]
            p[0] = min(255.0, p[0] + color[0])
            p[1] = min(255.0, p[1] + color[1])
            p[2] = min(255.0, p[2] + color[2])

    def pixels(self) -> list:
        return [(int(p[0]), int(p[1]), int(p[2])) for p in self.buf]


def rand(seed: int | None = None) -> _random.Random:
    """A private random generator; pass a seed for repeatable patterns."""
    return _random.Random(seed)


def sparkle(n: int, rate: float, rng: _random.Random | None = None) -> list:
    """Indices that should spark this frame; rate = expected sparks per frame."""
    rng = rng or _random
    count = int(rate) + (1 if rng.random() < rate - int(rate) else 0)
    return [rng.randrange(n) for _ in range(count)]
