#!/usr/bin/env python3
"""Render an original Carnatic Bhairavi ambient passage and its light score."""
import argparse
import json
from pathlib import Path
import sys

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from animations import bhairavi_lamplight as visual
from tools.loop_bundle import new_destination, print_seams, write_bundle
from tools.music_build import RATE, load_bundle, preview

SA = 261.625565
# Continuous pitch gestures as (seconds within the phrase, semitones from Sa).
# The phrase outlines and the smaller hooked movements are both composed here.
# Bhairavi grammar reference: Nuttall, Serra & Pearson (2024), §3.
PHRASES = (
    (0.8, "S G2 R2 G2 M1 G2 R2 S", (
        (0, 0), (0.92, 0), (1.38, 3.15), (1.65, 2.05), (1.98, 2),
        (2.42, 3.45), (2.78, 2.25), (3.14, 3.55), (3.5, 2.55), (4.08, 5),
        (5.57, 4.92), (6.16, 3.4), (6.48, 2.1), (6.82, 3.3), (7.24, 2),
        (8.1, 2), (8.56, 0), (10.0, 0))),
    (12.65, "R2 G2 M1 P M1 G2 R2", (
        (0, 2), (0.5, 2.04), (0.93, 3.5), (1.25, 2.2), (1.64, 3.38),
        (2.12, 5), (3.1, 4.92), (3.7, 7), (5.6, 7), (6.28, 5),
        (7.55, 5), (8.24, 3.42), (8.59, 2.2), (8.93, 3.25), (9.4, 2), (10.2, 2))),
    (24.55, "M1 P D2 N2 S' N2 D1 P", (
        (0, 5), (0.7, 5), (1.32, 7), (2.55, 7), (2.96, 9), (3.45, 10.4),
        (3.84, 9.45), (4.23, 10.6), (4.75, 12), (6.32, 12),
        (6.94, 10.55), (7.27, 9.55), (7.6, 10.42), (8.12, 8.3),
        (8.55, 7.6), (8.92, 8.15), (9.38, 7), (10.25, 7))),
    (36.7, "P N2 S' N2 D1 P M1", (
        (0, 7), (0.85, 7), (1.85, 10.3), (2.2, 9.42), (2.55, 10.55),
        (3.18, 12), (4.46, 12), (5.12, 10.6), (5.47, 9.65), (5.86, 10.4),
        (6.36, 8.25), (6.68, 7.55), (7.03, 8.18), (7.52, 7),
        (8.45, 7), (9.1, 5), (10.1, 5))),
    (48.65, "P M1 G2 R2 G2 M1 G2 R2", (
        (0, 7), (0.8, 7), (1.48, 5), (2.38, 5), (2.91, 3.5), (3.24, 2.15),
        (3.66, 3.42), (4.06, 2.1), (4.63, 2), (5.13, 3.5), (5.52, 2.4),
        (6.15, 5), (7.27, 5), (7.95, 3.45), (8.29, 2.1), (8.63, 3.32),
        (9.12, 2), (10.05, 2))),
    (60.8, "M1 G2 R2 S", (
        (0, 5), (1.15, 5), (1.88, 3.48), (2.2, 2.16), (2.58, 3.4),
        (2.92, 2.14), (3.26, 3.25), (3.76, 2), (4.65, 2),
        (5.37, 0), (8.75, 0))),
)


def smooth(value):
    return value * value * (3 - 2 * value)


def phrase_voice(knots):
    times, pitches = np.array(knots).T
    t = np.arange(round(times[-1] * RATE)) / RATE
    segment = np.searchsorted(times, t, side="right") - 1
    step = smooth((t - times[segment]) / (times[segment + 1] - times[segment]))
    pitch = pitches[segment] + (pitches[segment + 1] - pitches[segment]) * step
    phase = (2 * np.pi / RATE) * np.cumsum(SA * np.exp2(pitch / 12))
    tone = np.sin(phase) + 0.17 * np.sin(2 * phase) + 0.13 * np.sin(3 * phase)
    tone += 0.038 * np.sin(4 * phase) + 0.025 * np.sin(5 * phase)
    envelope = smooth(np.minimum(t / 0.28, 1))
    envelope *= smooth(np.minimum((times[-1] - t) / 1.55, 1))
    return tone * envelope * (0.94 + 0.06 * np.sin(2 * np.pi * 1.15 * t))


def drone_string(frequency):
    t = np.arange(RATE * 10) / RATE
    phase = 2 * np.pi * frequency * t
    tone = np.zeros_like(t)
    for partial in range(1, 10):
        # The bridge gives the higher partials a short shimmer over the body.
        decay = np.exp(-t * (0.30 + 0.16 * partial))
        shimmer = 1 + 0.16 * np.sin(2 * np.pi * (0.4 + partial * 0.14) * t)
        tone += np.sin(phase * partial * (1 + 0.00007 * partial)) * decay * shimmer / partial
    return tone * smooth(np.minimum(t / 0.08, 1)) * smooth(np.minimum((10 - t) / 1.25, 1))


def add_wrapped(track, start, mono, left, right):
    at = round(start * RATE) % len(track)
    pcm = mono[:, None] * (left, right)
    split = min(len(pcm), len(track) - at)
    track[at:at + split] += pcm[:split]
    track[:len(pcm) - split] += pcm[split:]


def mix(phrases, duration):
    drone = np.zeros((duration * RATE, 2), dtype=np.float32)
    solo = np.zeros_like(drone)
    # Pa, Sa, Sa, low Sa, already ringing as the loop comes around.
    strings = [(0.0, 0.75, 0.071, 0.055), (1.35, 0.5, 0.046, 0.063),
               (2.68, 0.50015, 0.058, 0.046), (4.23, 0.25, 0.073, 0.077)]
    for offset, ratio, left, right in strings:
        wave = drone_string(SA * ratio)
        for start in range(0, duration, 6):
            add_wrapped(drone, start + offset, wave, left, right)
    for start, _, knots in phrases:
        add_wrapped(solo, start, phrase_voice(knots), 0.115, 0.108)
    track = drone + solo
    for delay, gain in ((0.16, 0.14), (0.39, 0.095), (0.71, 0.055), (1.19, 0.026)):
        track += np.roll(solo[:, ::-1], round(delay * RATE), axis=0) * gain
    track *= 0.29 / np.max(np.abs(track))
    return track


def build(out, volume, *, animation=visual, phrases=PHRASES,
          section_names=("Opening", "Upper Sa", "Return")):
    duration = animation.MUSICAL_CONTEXT["duration"]
    destination = new_destination(out, animation)
    track = mix(phrases, duration)
    boundaries = [cue["start_s"] for cue in animation.LIGHT_SCORE] + [duration]
    sections = [dict(name=label, start=start * RATE, end=end * RATE,
                     bpm=40, instrument="flute", pitches=[67])
                for label, start, end in zip(section_names, boundaries[:-1], boundaries[1:], strict=True)]
    sample = phrase_voice(((0, 7), (1.8, 7))) * 0.1
    frames = write_bundle(
        destination, animation, track, title=destination.name.replace("_", " ").title(), sections=sections,
        samples=[(dict(instrument="flute", pitch=67, file="pa.wav"), np.column_stack((sample, sample)))],
        files={"score.json": json.dumps(phrases, indent=2) + "\n"}, score="score.json")
    rms = [np.sqrt(np.mean(track[start * RATE:end * RATE] ** 2))
           for start, end in zip(boundaries, boundaries[1:])]
    print(f"{duration}s, peak {np.max(np.abs(track)):.3f}, section RMS {np.round(rms, 3)}", flush=True)
    print_seams(track, frames)
    print(preview(load_bundle(destination), out, stimuli=[], volume=volume), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=ROOT / "music" / "out")
    parser.add_argument("--preview-volume", type=float, default=1.0)
    args = parser.parse_args()
    build(args.out, args.preview_volume)
