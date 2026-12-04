"""The `sdk` object passed to every animation's setup() and render().

Animations never import this package directly; they use the `sdk` argument:
    sdk.hsv(...), sdk.palette(...), sdk.wave(...), sdk.noise(...), sdk.Trail(n),
    sdk.audio.bass, sdk.audio.beat, sdk.frame, sdk.n, sdk.np (numpy) ...
"""
from __future__ import annotations

import math

import numpy as np

from . import color, motion
from .audio import NUM_BANDS, AudioFeatures, SyntheticAudio

__all__ = ["SDK", "AudioFeatures", "SyntheticAudio", "NUM_BANDS"]


class BranchView:
    """A local coordinate system and scratch state within the shared frame."""
    def __init__(self,branch):
        self.name=branch.name
        self.n=branch.count
        self.offset=branch.offset
        self.slice=branch.slice
        self.indices=np.arange(branch.offset,branch.offset+branch.count)
        self.u=np.linspace(0,1,branch.count)
        self.state={}

    def view(self,frame):
        return frame[self.slice]

    def paint(self,frame,pixels):
        pixels=np.asarray(pixels)
        if pixels.shape not in ((3,),(self.n,3)):
            raise ValueError(f'branch {self.name} needs a color or ({self.n}, 3) pixels')
        frame[self.slice]=pixels


class SDK:
    # color
    hsv = staticmethod(color.hsv)
    rgb = staticmethod(color.rgb)
    scale = staticmethod(color.scale)
    blend = staticmethod(color.blend)
    add = staticmethod(color.add)
    palette = staticmethod(color.palette)
    gamma = staticmethod(color.gamma)
    kelvin = staticmethod(color.kelvin)
    PALETTES = tuple(sorted(color.PALETTES))
    BLACK = color.BLACK
    WHITE = color.WHITE

    # motion / shape
    wave = staticmethod(motion.wave)
    triangle = staticmethod(motion.triangle)
    saw = staticmethod(motion.saw)
    pulse = staticmethod(motion.pulse)
    ease_in = staticmethod(motion.ease_in)
    ease_out = staticmethod(motion.ease_out)
    ease_in_out = staticmethod(motion.ease_in_out)
    lerp = staticmethod(motion.lerp)
    clamp = staticmethod(motion.clamp)
    noise = staticmethod(motion.noise)
    gradient = staticmethod(motion.gradient)
    mirror = staticmethod(motion.mirror)
    Trail = motion.Trail
    rand = staticmethod(motion.rand)
    sparkle = staticmethod(motion.sparkle)

    # libraries animations may use through the sdk
    math = math
    np = np

    def __init__(self, n: int, branches=None):
        from ..layout import Layout
        layout=Layout(n,branches)
        self.n = n
        self.branches={b.name:BranchView(b) for b in layout.branches}
        self.frame = 0
        self.audio = AudioFeatures()
        self.state = {}  # scratch space that persists between frames

    def branch(self,name):
        return self.branches[name]

    def canvas(self):
        return np.zeros((self.n,3),dtype=float)
