#!/usr/bin/env python3
"""Compose and render two original raga studies using modeled plucked strings."""
import argparse
from dataclasses import dataclass
import json
from pathlib import Path
import sys

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from animations import brass_and_indigo as visual
from tools.bhairavi_lamplight import SA, add_wrapped, drone_string, smooth
from tools.loop_bundle import new_destination, print_seams, write_bundle
from tools.music_build import RATE, load_bundle, preview

DURATION = visual.MUSICAL_CONTEXT["duration"]
# Pitch anchors in semitones relative to Sa. Between anchors, the bent string
# stays sounding; successive rows re-pluck it. Each gesture is newly composed.
NAATTAI = (
    (0.45, 1.24, .64, (0, 0, 3.15, 3, 0)),
    (1.70, 1.06, .73, (3, 3.08, 4, 4)),
    (2.84, 1.85, .72, (5, 5, 5, 4.1, 5)),
    (4.91, 2.30, .77, (7, 7, 7, 7)),
    (7.60, 1.0, .58, (5, 5, 4)),
    (8.66, 1.25, .59, (4, 5, 3.02, 3)),
    (10.03, 1.30, .53, (0, 0, 0)),
    (12.24, 1.0, .65, (0, 3.04, 3, 0)),
    (13.44, 1.15, .74, (3, 3, 4.1, 4)),
    (14.68, 1.72, .67, (5, 5, 7, 7)),
    (16.58, 1.9, .79, (7, 7, 7)),
    (18.65, 1.58, .66, (11, 10.75, 11, 11)),
    (20.47, 2.25, .72, (12, 12, 12)),
    (23.30, 1.28, .63, (12, 11, 11)),
    (24.70, 2.2, .74, (7, 7, 7)),
    (27.24, 1.7, .61, (5, 5, 5)),
    (29.25, 1.6, .59, (4, 4, 5, 5, 3.08)),
    (31.12, 1.1, .61, (3, 3, 3.18, 0)),
    (32.50, 2.25, .58, (0, 0, 0)),
    (36.04, 1.16, .55, (0, 0, 3.1, 3, 0)),
    (37.29, 1.15, .65, (3, 3, 4, 4)),
    (38.54, 1.48, .60, (5, 5, 4.03, 5, 3)),
    (40.1, 1.0, .59, (3, 3.11, 0, 0)),
    (41.25, 3.2, .56, (0, 0, 0)),
)
MALKAUNS = (
    (48.72, 3.8, .63, (0, 0, 0, -1.95, -2.30, -2.05, -2.38, -4.06)),
    (53.13, 3.35, .63, (-4.15, -4.43, -4.03, -4.39, -3.99, -2.14, -2.1)),
    (57.11, 3.6, .62, (-2.17, -2.43, -2.09, -1.89, 0, 0, 0)),
    (62.12, 2.3, .62, (0, 0, 2.72, 3.05, 2.63, 3.0)),
    (64.28, 4.12, .76, (5, 5, 5, 5)),
    (69.14, 2.6, .61, (3.0, 2.68, 3.08, 2.69, 3, 5)),
    (72.13, 2.66, .68, (5, 5, 7.68, 8.04, 7.65, 7.98)),
    (75.26, 1.74, .58, (9.81, 10.02, 9.66, 9.89)),
    (77.64, 2.54, .62, (8.01, 7.67, 7.97, 7.71, 5)),
    (80.3, 3.8, .72, (5, 5, 5, 5)),
    (85.10, 2.98, .59, (5, 5, 3.0, 2.68, 3.0, 2.74, 0)),
    (88.46, 4.62, .58, (0, 0, 0, 0)),
)


@dataclass(frozen=True)
class String:
    harmonics: int
    pluck: float
    damping: float
    brightness: float
    bridge: float


VEENA = String(13, 0.19, 0.97, 1.20, 0.34)
SURBAHAR = String(10, 0.25, 0.56, 1.65, 0.17)


def pluck(length, anchors, string):
    t = np.arange(round(length * RATE)) / RATE
    along = t * (len(anchors) - 1) / length
    index = along.astype(int)
    stops = np.asarray(anchors)
    pitch = stops[index] + (stops[index + 1] - stops[index]) * smooth(along - index)
    frequency = SA * np.exp2(pitch / 12)
    phase = 2 * np.pi / RATE * np.cumsum(frequency)
    tone = np.zeros_like(t)
    for k in range(1, string.harmonics + 1):
        # Pluck location sets the modes; the high modes decay more quickly.
        weight = np.sin(np.pi * k * string.pluck) / k ** string.brightness
        partial = np.sin(k * phase * (1 + 0.00004 * k * k))
        ring = np.exp(-t * string.damping * (0.65 + 0.56 * k))
        tone += partial * ring * weight
    tone += string.bridge * np.sin(7 * phase) * np.exp(-56 * t)
    attack = smooth(np.minimum(t / 0.012, 1))
    release = smooth(np.minimum((length - t) / 0.24, 1))
    return tone * attack * release


def mix():
    drone = np.zeros((DURATION * RATE, 2), dtype=np.float32)
    solo = np.zeros_like(drone)
    sa = drone_string(SA / 2)
    low = drone_string(SA / 4)
    for start in range(0, DURATION, 6):
        add_wrapped(drone, start + 0.8, sa, .063, .076)
        add_wrapped(drone, start + 3.5, low, .077, .064)
    for start, ratio in [(s, 0.75) for s in range(0, 43, 6)] + [(s, 2 / 3) for s in range(48, 91, 6)]:
        # Only Sa remains around the transition. No Pa under Malkauns.
        jawari = drone_string(SA * ratio)[:RATE * 5]
        jawari[-RATE:] *= smooth(np.linspace(1, 0, RATE))
        add_wrapped(drone, start + 0.1, jawari, .059, .049)
    for score, string in ((NAATTAI, VEENA), (MALKAUNS, SURBAHAR)):
        for start, length, gain, anchors in score:
            add_wrapped(solo, start, pluck(length, anchors, string) * gain, .27, .24)
    audio = drone + solo
    for delay, gain in ((0.22, .115), (0.47, .075), (0.82, .035)):
        audio += np.roll(solo[:, ::-1], round(delay * RATE), axis=0) * gain
    audio *= min(0.32 / np.max(np.abs(audio)), 0.09 / np.sqrt(np.mean(audio ** 2)))
    return audio


def build(out):
    destination = new_destination(out, visual)
    audio = mix()
    sections = [dict(name=cue["name"], start=cue["start_s"] * RATE,
                     end=(cue["start_s"] + 48) * RATE, bpm=40, instrument="string", pitches=[60])
                for cue in visual.LIGHT_SCORE]
    sample = pluck(1.8, (0, 0), SURBAHAR) * 0.18
    frames = write_bundle(
        destination, visual, audio, title="Brass and Indigo", sections=sections,
        samples=[(dict(instrument="string", pitch=60, file="sa.wav"), np.column_stack((sample, sample)))],
        files={"score.json": json.dumps({"Naattai": NAATTAI, "Malkauns": MALKAUNS}, indent=2) + "\n"},
        score="score.json")
    print(f"{DURATION}s, peak {np.max(np.abs(audio)):.3f}, section RMS "
          f"{np.sqrt(np.mean(audio.reshape(2, -1) ** 2, axis=1)).round(3)}", flush=True)
    print_seams(audio, frames)
    print(preview(load_bundle(destination), out, stimuli=[], volume=1.0), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=ROOT / "music" / "out")
    args = parser.parse_args()
    build(args.out)
