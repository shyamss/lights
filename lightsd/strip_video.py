"""Render simulated frames as a realistic-looking LED string: glowing dots on a dark wire.

Used by `lights sim --video out.mp4 [--poster out.png]` to make short clips for the website.
Needs numpy and ffmpeg (libx264).
"""
from __future__ import annotations

import subprocess

import numpy as np

SPACING = 8          # pixels between LEDs
HEIGHT = 48          # frame height (even, for yuv420p)
CORE_SIGMA = 1.6     # LED body
GLOW_SIGMA = 6.5     # light spilling around it
GLOW = 0.45


def _profiles(n: int):
    width = n * SPACING
    xs = np.arange(width, dtype=np.float32)
    centers = (np.arange(n, dtype=np.float32) + 0.5) * SPACING
    d = xs[None, :] - centers[:, None]                         # (n, width)
    core_x = np.exp(-(d / CORE_SIGMA) ** 2 / 2)
    glow_x = np.exp(-(d / GLOW_SIGMA) ** 2 / 2)
    ys = np.arange(HEIGHT, dtype=np.float32) - (HEIGHT - 1) / 2
    core_y = np.exp(-(ys / CORE_SIGMA) ** 2 / 2)
    glow_y = np.exp(-(ys / GLOW_SIGMA) ** 2 / 2)
    # the unlit string: a thin dark wire with dim LED housings
    base = np.zeros((HEIGHT, width, 3), np.float32) + np.array((6, 6, 9), np.float32)
    wire = np.exp(-(ys / 0.9) ** 2 / 2)[:, None, None] * np.array((18, 18, 22), np.float32)
    housing = (core_y[:, None] * core_x.max(axis=0)[None, :])[:, :, None] * np.array((28, 28, 32), np.float32)
    return width, core_x, glow_x, core_y, glow_y, base + wire + housing


class StripRenderer:
    def __init__(self, n: int):
        self.n = n
        self.height = HEIGHT
        self.width, self.cx, self.gx, self.cy, self.gy, self.base = _profiles(n)

    def frame(self, rgb) -> np.ndarray:
        """rgb: flat bytes/list of n*3 values (or (n,3) array) -> (HEIGHT, width, 3) uint8 image."""
        c = np.asarray(list(rgb) if isinstance(rgb, (bytes, bytearray)) else rgb, np.float32).reshape(self.n, 3)
        core = (c.T @ self.cx).T                                # (width, 3)
        glow = (c.T @ self.gx).T
        img = self.cy[:, None, None] * core[None] * 1.15 + self.gy[:, None, None] * glow[None] * GLOW
        img = self.base + img
        # hot LEDs bloom toward white instead of clipping to flat colour
        over = np.clip(img.max(axis=2, keepdims=True) - 255.0, 0, None)
        img = img + over * 0.5
        return np.clip(img, 0, 255).astype(np.uint8)


class LayoutRenderer:
    """One independently rendered row per named branch, in configuration order."""
    def __init__(self,layout):
        self.layout=layout
        self.rows=[(branch,StripRenderer(branch.count)) for branch in layout.branches]
        self.width=max(renderer.width for branch,renderer in self.rows)
        self.height=HEIGHT*len(self.rows)

    def frame(self,rgb):
        pixels=np.frombuffer(rgb,np.uint8).reshape(self.layout.n,3) if isinstance(rgb,(bytes,bytearray)) else np.asarray(rgb).reshape(self.layout.n,3)
        image=np.zeros((self.height,self.width,3),np.uint8)
        for i,(branch,renderer) in enumerate(self.rows):
            start=(self.width-renderer.width)//2
            image[i*HEIGHT:(i+1)*HEIGHT,start:start+renderer.width]=renderer.frame(pixels[branch.slice])
        return image


def write_video(path: str, frames, n: int, fps: int, poster: str | None = None, poster_index: int | None = None, layout=None):
    """frames: iterable of per-frame rgb (n*3). Writes H.264 MP4 (no audio, loop-friendly, web-ready)."""
    r = LayoutRenderer(layout) if layout is not None else StripRenderer(n)
    cmd = ["ffmpeg", "-loglevel", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24",
           "-s", f"{r.width}x{r.height}", "-r", str(fps), "-i", "-",
           "-c:v", "libx264", "-preset", "slow", "-crf", "24", "-pix_fmt", "yuv420p",
           "-movflags", "+faststart", "-an", path]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    still = None
    frames = list(frames)
    pick = len(frames) // 3 if poster_index is None else poster_index
    for i, f in enumerate(frames):
        img = r.frame(f)
        if i == pick:
            still = img
        proc.stdin.write(img.tobytes())
    proc.stdin.close()
    if proc.wait() != 0:
        raise RuntimeError("ffmpeg failed")
    if poster and still is not None:
        from .cli import write_png
        write_png(poster, [bytes(row.reshape(-1)) for row in still], r.width)
