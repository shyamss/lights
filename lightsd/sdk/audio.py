"""Audio features exposed to animations as `sdk.audio`.

All values are safe defaults (zeros, bpm 0) when no audio source is running,
so audio-reactive animations still render something sensible in silence.
"""
from __future__ import annotations

import math
from dataclasses import asdict, dataclass, field

NUM_BANDS = 8


@dataclass
class AudioFeatures:
    level: float = 0.0          # overall loudness, 0..1 (auto-gain normalized)
    bands: list = field(default_factory=lambda: [0.0] * NUM_BANDS)  # low -> high, 0..1
    bass: float = 0.0           # 0..1
    mid: float = 0.0            # 0..1
    treble: float = 0.0         # 0..1
    beat: bool = False          # True on the first frame after a detected beat
    onset: bool = False         # True on the first frame after a note/transient onset
    beat_phase: float = 0.0     # 0..1, position between the last beat and the next expected one
    bpm: float = 0.0            # estimated tempo, 0 if unknown
    active: bool = False        # True when a live (or synthetic) source is feeding data

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, d: dict | None) -> "AudioFeatures":
        if not d:
            return cls()
        known = {k: d[k] for k in cls.__dataclass_fields__ if k in d}
        return cls(**known)


class SyntheticAudio:
    """Deterministic fake music for validation and `lights sim`.

    Kick on every beat, hi-hat on off-beats, a slow swelling pad.
    """

    def __init__(self, bpm: float = 120.0):
        self.bpm = bpm
        self._last_beat_idx = -1
        self._last_onset_idx = -1

    def features(self, t: float) -> AudioFeatures:
        period = 60.0 / self.bpm
        beat_idx = int(t // period)
        phase = (t % period) / period
        half_idx = int(t // (period / 2))

        beat = beat_idx != self._last_beat_idx
        onset = half_idx != self._last_onset_idx
        self._last_beat_idx = beat_idx
        self._last_onset_idx = half_idx

        kick = math.exp(-phase * 8)                       # decays after each beat
        hat = math.exp(-((phase + 0.5) % 1.0) * 14)       # off-beat transient
        pad = 0.35 + 0.25 * math.sin(t * 0.5)
        bands = []
        for i in range(NUM_BANDS):
            x = i / (NUM_BANDS - 1)
            v = kick * max(0.0, 1 - x * 2.2) + hat * max(0.0, x * 1.6 - 0.6) + pad * 0.6 * math.sin(math.pi * x)
            bands.append(min(1.0, max(0.0, v)))
        bass = sum(bands[:2]) / 2
        mid = sum(bands[2:5]) / 3
        treble = sum(bands[5:]) / 3
        return AudioFeatures(
            level=min(1.0, 0.25 + 0.6 * kick + 0.15 * hat),
            bands=bands, bass=bass, mid=mid, treble=treble,
            beat=beat, onset=onset, beat_phase=phase, bpm=self.bpm, active=True,
        )
