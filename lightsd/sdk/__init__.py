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

    def __init__(self, n: int):
        self.n = n
        self.frame = 0
        self.audio = AudioFeatures()
        self.state = {}  # scratch space that persists between frames
