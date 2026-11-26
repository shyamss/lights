"""Color helpers. Colors are (r, g, b) tuples of ints 0..255."""
from __future__ import annotations

import colorsys
import math

PALETTES = {
    # stops are (position 0..1, (r, g, b)); interpolated linearly, wrapping is not implied
    "rainbow": [(0.0, (255, 0, 0)), (1 / 6, (255, 255, 0)), (2 / 6, (0, 255, 0)), (3 / 6, (0, 255, 255)),
                (4 / 6, (0, 0, 255)), (5 / 6, (255, 0, 255)), (1.0, (255, 0, 0))],
    "fire": [(0.0, (0, 0, 0)), (0.3, (120, 0, 0)), (0.6, (255, 60, 0)), (0.85, (255, 160, 0)), (1.0, (255, 230, 120))],
    "ocean": [(0.0, (0, 0, 40)), (0.35, (0, 40, 140)), (0.65, (0, 140, 200)), (0.85, (60, 220, 230)), (1.0, (200, 255, 255))],
    "forest": [(0.0, (0, 30, 0)), (0.4, (20, 110, 10)), (0.7, (90, 170, 20)), (1.0, (200, 220, 80))],
    "party": [(0.0, (90, 0, 170)), (0.25, (255, 0, 120)), (0.5, (255, 120, 0)), (0.75, (0, 200, 255)), (1.0, (90, 0, 170))],
    "warm": [(0.0, (60, 10, 0)), (0.5, (255, 110, 20)), (1.0, (255, 200, 120))],
    "ice": [(0.0, (0, 10, 40)), (0.5, (80, 160, 255)), (1.0, (230, 245, 255))],
}

BLACK = (0, 0, 0)
WHITE = (255, 255, 255)


def _clamp8(v: float) -> int:
    return 0 if v <= 0 else 255 if v >= 255 else int(v + 0.5)


def hsv(h: float, s: float = 1.0, v: float = 1.0) -> tuple:
    """Hue 0..1 (wraps), saturation 0..1, value 0..1 -> (r, g, b)."""
    r, g, b = colorsys.hsv_to_rgb(h % 1.0, max(0.0, min(1.0, s)), max(0.0, min(1.0, v)))
    return (_clamp8(r * 255), _clamp8(g * 255), _clamp8(b * 255))


def rgb(r: float, g: float, b: float) -> tuple:
    """Clamp any numbers to a valid color tuple."""
    return (_clamp8(r), _clamp8(g), _clamp8(b))


def scale(c: tuple, k: float) -> tuple:
    """Dim/brighten a color by factor k."""
    return (_clamp8(c[0] * k), _clamp8(c[1] * k), _clamp8(c[2] * k))


def blend(a: tuple, b: tuple, t: float) -> tuple:
    """Linear mix: t=0 -> a, t=1 -> b."""
    t = max(0.0, min(1.0, t))
    return (_clamp8(a[0] + (b[0] - a[0]) * t), _clamp8(a[1] + (b[1] - a[1]) * t), _clamp8(a[2] + (b[2] - a[2]) * t))


def add(a: tuple, b: tuple) -> tuple:
    """Additive mix (saturating)."""
    return (_clamp8(a[0] + b[0]), _clamp8(a[1] + b[1]), _clamp8(a[2] + b[2]))


def palette(name: str, x: float, wrap: bool = True) -> tuple:
    """Sample a named palette at x (0..1). wrap=True makes x periodic."""
    stops = PALETTES.get(name)
    if stops is None:
        raise ValueError(f"unknown palette {name!r}; choose from {sorted(PALETTES)}")
    x = x % 1.0 if wrap else max(0.0, min(1.0, x))
    for (p0, c0), (p1, c1) in zip(stops, stops[1:]):
        if x <= p1:
            return blend(c0, c1, (x - p0) / (p1 - p0) if p1 > p0 else 0.0)
    return stops[-1][1]


def gamma(c: tuple, g: float = 2.2) -> tuple:
    """Perceptual correction: makes fades look smoother on LEDs."""
    return tuple(_clamp8(255 * (ch / 255) ** g) for ch in c)


def kelvin(temp: float) -> tuple:
    """Approximate color of a black body at `temp` Kelvin (1000..12000)."""
    t = max(1000.0, min(12000.0, temp)) / 100.0
    if t <= 66:
        r = 255
        g = 99.4708025861 * math.log(t) - 161.1195681661
        b = 0 if t <= 19 else 138.5177312231 * math.log(t - 10) - 305.0447927307
    else:
        r = 329.698727446 * (t - 60) ** -0.1332047592
        g = 288.1221695283 * (t - 60) ** -0.0755148492
        b = 255
    return (_clamp8(r), _clamp8(g), _clamp8(b))
