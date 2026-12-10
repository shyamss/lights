#!/usr/bin/env python3
"""Compose and render the original 64-second Stillwater Lullaby loop."""
import argparse
import json
from pathlib import Path
import sys

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from animations import stillwater_lullaby as visual
from tools.loop_bundle import new_destination, print_seams, write_bundle
from tools.music_build import RATE, Note, load_bundle, preview

DURATION = visual.MUSICAL_CONTEXT["duration"]
# Eight two-bar phrases in D. Shared pitches are held across changes below.
HARMONY = (
    (38, 57, 61, 64, 66), (37, 57, 59, 64, 69),
    (35, 57, 61, 62, 66), (43, 55, 57, 59, 66),
    (42, 57, 61, 64, 66), (40, 55, 59, 62, 66),
    (43, 55, 57, 59, 66), (45, 55, 59, 62, 64),
)
MELODY = (
    ((0.45, 69), (2.1, 73), (3.7, 76), (6.1, 74)),
    ((0.75, 73), (2.5, 71), (4.4, 69)),
    ((1.1, 66), (2.8, 69), (5.2, 73), (6.75, 71)),
    ((0.8, 69), (2.4, 67), (4.1, 66)),
    ((0.45, 69), (1.95, 73), (3.6, 78), (5.8, 76)),
    ((0.65, 74), (2.55, 71), (4.45, 66)),
    ((0.9, 67), (2.8, 71), (4.65, 74), (6.6, 73)),
    ((0.75, 71), (2.35, 69), (4.15, 64), (6.35, 66)),
)


def compose():
    notes = []
    for phrase, (chord, melody) in enumerate(zip(HARMONY, MELODY)):
        start = phrase * 8
        notes.append(Note(start - 0.6, 9.4, chord[0], 37, "foundation"))
        for index, pitch in enumerate(chord[1:]):
            previous = HARMONY[phrase - 1][1:]
            if pitch in previous:
                continue
            sustain = 1
            while sustain < len(HARMONY) and pitch in HARMONY[(phrase + sustain) % 8][1:]:
                sustain += 1
            notes.append(Note(start - 1.0 + index * 0.18, sustain * 8 + 2.0,
                              pitch, 26 + index, "pad"))
        for index, (offset, pitch) in enumerate(melody):
            notes.append(Note(start + offset, 4.0, pitch, (42, 37, 40, 33)[index], "keys"))
        if phrase in (0, 2, 4, 6):
            notes.append(Note(start + 5.75, 5.0, (81, 78, 85, 83)[phrase // 2], 27, "glass"))
    return notes


def voice(note):
    t = np.arange(round(note.dur * RATE)) / RATE
    phase = 2 * np.pi * 440 * 2 ** ((note.pitch - 69) / 12) * t
    if note.instrument == "pad":
        slow = 0.035 * np.sin(2 * np.pi * 0.37 * t)
        tone = 0.65 * np.sin(phase + slow) + 0.22 * np.sin(phase * 1.0018) + 0.09 * np.sin(2 * phase)
        attack, release = 2.1, 2.5
    elif note.instrument == "foundation":
        tone = 0.72 * np.sin(phase) + 0.23 * np.sin(phase * 2) + 0.05 * np.sin(phase * 3)
        attack, release = 1.8, 2.0
    elif note.instrument == "glass":
        tone = np.sin(phase) + 0.22 * np.sin(phase * 2.006) * np.exp(-1.2 * t)
        tone *= np.exp(-0.79 * t)
        attack, release = 0.095, 1.3
    else:
        tone = np.sin(phase) + 0.27 * np.sin(2 * phase) * np.exp(-1.8 * t)
        tone += 0.08 * np.sin(3.003 * phase) * np.exp(-3.2 * t)
        tone *= np.exp(-0.91 * t)
        attack, release = 0.052, 0.8
    enter = np.sin(np.pi / 2 * np.minimum(t / attack, 1)) ** 2
    leave = np.sin(np.pi / 2 * np.clip((note.dur - t) / release, 0, 1)) ** 2
    return tone * enter * leave * (note.velocity / 64)


def mix(notes):
    length = RATE * DURATION
    track = np.zeros((length, 2), dtype=np.float32)
    resonances = np.zeros_like(track)
    for index, note in enumerate(notes):
        pan = 0.5 if note.instrument == "foundation" else (0.31, 0.64, 0.43, 0.70)[index % 4]
        weight = {"foundation": 0.20, "pad": 0.136, "keys": 0.32, "glass": 0.12}[note.instrument]
        pcm = voice(note)[:, None] * weight * np.sqrt((1 - pan, pan))
        # Wrap notes and stereo reflections across the seam, including pre-roll.
        at = round(note.t * RATE) % length
        split = min(len(pcm), length - at)
        target = resonances if note.instrument in ("keys", "glass") else track
        target[at:at + split] += pcm[:split]
        target[:len(pcm) - split] += pcm[split:]
    track += resonances
    for delay, level, crossed in ((0.29, 0.17, True), (0.67, 0.14, False),
                                  (1.13, 0.10, True), (1.71, 0.07, False),
                                  (2.37, 0.045, True)):
        source = resonances[:, ::-1] if crossed else resonances
        track += np.roll(source, round(delay * RATE), axis=0) * level
    # Bound the playback level without introducing gain movement or a seam fade.
    track *= 0.30 / np.max(np.abs(track))
    return track


def build(out, make_preview, volume):
    destination = new_destination(out, visual)
    notes = compose()
    track = mix(notes)
    sections = [dict(name=name, start=i * 16 * RATE, end=(i + 1) * 16 * RATE,
                     instrument="glass", pitches=[81], bpm=60)
                for i, name in enumerate(("Gold reflections", "Deep water", "Opening", "Return"))]
    sample = voice(Note(0, 4, 81, 27, "glass")) * 0.2
    frames = write_bundle(
        destination, visual, track, title="Stillwater Lullaby", sections=sections,
        samples=[(dict(instrument="glass", pitch=81, file="glass.wav"), np.column_stack((sample, sample)))],
        files={"score.json": json.dumps([vars(note) for note in notes], indent=2) + "\n"}, score="score.json")
    rms = np.sqrt(np.mean(track.reshape(4, -1) ** 2, axis=1))
    print(f"{DURATION}s, {len(notes)} notes, peak {np.max(np.abs(track)):.3f}, section RMS {rms.round(3)}")
    print_seams(track, frames)
    if make_preview:
        print(preview(load_bundle(destination), out, stimuli=[], volume=volume))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=ROOT / "music" / "out")
    parser.add_argument("--no-preview", action="store_true")
    parser.add_argument("--preview-volume", type=float, default=1.0)
    args = parser.parse_args()
    build(args.out, not args.no_preview, args.preview_volume)
