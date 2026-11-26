"""Effects: each is f(t, n) -> list of n (r, g, b) tuples, 0-255.

t = seconds since start (float), n = pixel count (100).
Pixels 0-49 = string 1 (GPIO16), 50-99 = string 2 (GPIO17).
Add new effects here, or point --effect at any module:function.
"""
import colorsys
import math


def _hsv(h, s=1.0, v=1.0):
    r, g, b = colorsys.hsv_to_rgb(h % 1.0, s, v)
    return int(r * 255), int(g * 255), int(b * 255)


def rainbow(t, n):
    return [_hsv(i / n + t * 0.2) for i in range(n)]


def static_rainbow(t, n):
    """Unchanging frame, re-sent every tick (flicker test: isolates signal glitches)."""
    return [_hsv(i / n) for i in range(n)]


def spectrum_rainbow(t, n):
    """FastLED-style rainbow: linear blend between primaries, R+G+B = 255."""
    out = []
    for i in range(n):
        h = (i / n + t * 0.2) % 1.0 * 3
        seg, f = int(h), h - int(h)
        up, down = int(255 * f), 255 - int(255 * f)
        out.append([(down, up, 0), (0, down, up), (up, 0, down)][seg])
    return out


def chase(t, n):
    head = int(t * 30) % n
    out = []
    for i in range(n):
        d = (head - i) % n
        v = max(0.0, 1.0 - d / 8)
        out.append(_hsv(t * 0.05, 1.0, v))
    return out


def breathe(t, n):
    v = (math.sin(t * 2) + 1) / 2
    return [(int(255 * v), int(80 * v), 0)] * n


def white(t, n):
    """Solid white (full value; firmware scales by BRIGHTNESS and caps current)."""
    return [(255, 255, 255)] * n


def rgb_check(t, n):
    """Cycle red/green/blue every second (color-order sanity check)."""
    c = [(255, 0, 0), (0, 255, 0), (0, 0, 255)][int(t) % 3]
    return [c] * n
