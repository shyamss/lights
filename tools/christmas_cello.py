#!/usr/bin/env python3
"""A sedate four-cello Silent Night arrangement with a shared note/light score."""
from __future__ import annotations

import argparse
from collections import Counter
import hashlib
import json
import math
from pathlib import Path
import sys
import tempfile
import zipfile

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tools import music_build as renderer
from lightsd.music.bundle import load_bundle
from lightsd.sdk import SDK

RATE, FPS = renderer.RATE, renderer.FPS
PROGRAMS = {f'cello_{i + 1}': 42 for i in range(4)}
PANS = dict(zip(PROGRAMS, (25, 51, 77, 102)))
COLORS = [(220, 190, 130), (180, 14, 35), (10, 145, 58), (230, 165, 35)]

# Traditional melody, in quarter-note beats; six beats per two-bar phrase in 6/8.
MELODY = [
    [(55, 1.5), (57, .5), (55, 1), (52, 3)],
    [(55, 1.5), (57, .5), (55, 1), (52, 3)],
    [(62, 2), (62, 1), (59, 3)],
    [(60, 2), (60, 1), (55, 3)],
    [(57, 2), (57, 1), (60, 1.5), (59, .5), (57, 1)],
    [(55, 1.5), (57, .5), (55, 1), (52, 3)],
    [(57, 2), (57, 1), (60, 1.5), (59, .5), (57, 1)],
    [(55, 1.5), (57, .5), (55, 1), (52, 3)],
    [(62, 2), (62, 1), (65, 1.5), (62, .5), (59, 1)],
    [(60, 3), (64, 3)],
    [(60, 1.5), (55, .5), (52, 1), (55, 1.5), (53, .5), (50, 1)],
    [(48, 6)],
]
HARMONY = ['C', 'C', 'G', 'C', 'F', 'C', 'F', 'C', 'G', 'C', 'C', 'C']
VOICINGS = {'C': (52, 43, 36), 'F': (48, 45, 41), 'G': (50, 47, 43)}


def compose():
    notes = []

    def add(t, beats, pitch, velocity, part):
        # Each part is monophonic, with a little bow lift before the next note.
        notes.append(renderer.Note(t, beats * .94, pitch, velocity, f'cello_{part + 1}'))

    # Four quiet entries establish the voices before the familiar tune begins.
    for part, pitch in enumerate((55, 52, 43, 36)):
        add(part * .35, 3.5 - part * .35, pitch, 43 - part * 2, part)
        add(4, 3.6, (57, 48, 45, 41)[part], 42 - part * 2, part)
    for verse, origin in enumerate((8, 88)):
        lead = verse  # the second verse passes the tune to cello II
        harmony_part = 1 - lead
        for phrase, melody in enumerate(MELODY):
            start = origin + phrase * 6
            cursor = start
            for pitch, beats in melody:
                add(cursor, beats, pitch, 54 + (phrase % 3) - verse * 2, lead)
                cursor += beats
            chord = HARMONY[phrase]
            middle, tenor, bass = VOICINGS[chord]
            if phrase == 10:
                # The final line turns to the dominant before resolving to C.
                for offset, harmony in ((0, 'C'), (3, 'G')):
                    mid, ten, low = VOICINGS[harmony]
                    add(start + offset, 3, mid, 43, harmony_part)
                    add(start + offset, 3, ten, 41, 2)
                    add(start + offset, 3, low, 42, 3)
            else:
                add(start, 6, middle, 43 + verse, harmony_part)
                # A restrained inner reply gives cello III a line of its own.
                add(start, 3, tenor, 41, 2)
                add(start + 3, 3, tenor + (2 if chord == 'C' and phrase % 2 == 0 else 0), 40, 2)
                add(start, 6, bass, 42, 3)
        if verse == 0:
            for part, pitch in enumerate((55, 50, 47, 43)):
                add(80, 3.8, pitch, 40, part)
                add(84, 3.7, (55, 52, 43, 36)[part], 41, part)
    for part, pitch in enumerate((60, 52, 43, 36)):
        add(160, 7.5, pitch, 40 - part, part)
    duration = 172 * RATE
    sections = [dict(start=a * RATE, end=b * RATE, name=label, bpm=60,
                     instrument=instrument, pitches=pitches)
                for a, b, label, instrument, pitches in [
                    (0, 8, 'Four candles', 'cello_1', [48, 52, 55]),
                    (8, 80, 'Silent Night - first verse', 'cello_1', [48, 52, 55]),
                    (80, 88, 'Candlelit answer', 'cello_2', [48, 52, 55]),
                    (88, 160, 'Silent Night - second verse', 'cello_2', [48, 52, 55]),
                    (160, 172, 'Peaceful cadence', 'cello_1', [48, 52, 55])]]
    return sorted(notes, key=lambda n: (n.t, n.instrument)), sections, duration


def animation_source(notes, duration):
    rows = [(round(n.t, 4), round(n.dur, 4), n.pitch, n.velocity, int(n.instrument[-1]) - 1) for n in notes]
    return '''META = {
    "name": "christmas_cello_quartet",
    "description": "Four candlelit cello voices in ivory, cranberry, evergreen and gold, scored to a gentle Silent Night quartet",
    "audio": False,
}
PARAMS = {"glow": 1.0}  # brightness of the scored light voices

DURATION = ''' + repr(duration / RATE) + '''
COLORS = ''' + repr(COLORS) + '''
NOTES = ''' + repr(rows) + '''


def render(t, dt, n, sdk, params):
    # This standalone light score pairs with the music bundle of the same name.
    np = sdk.np
    t = t % DURATION
    idx = np.arange(n, dtype=float)
    out = np.zeros((n, 3), float)
    for start, dur, pitch, velocity, part in NOTES:
        age = t - start
        if age < 0 or age > dur + 0.45:
            continue
        left, right = (part + 0.08) * n / 4, (part + 0.92) * n / 4 - 1
        register = sdk.clamp((pitch - 36) / 31)
        position = left + (right - left) * register
        attack = min(1.0, age / 0.16)
        release = sdk.clamp((dur + 0.45 - age) / 0.45)
        bow = 0.72 + 0.28 * sdk.math.sin(sdk.math.pi * min(1.0, age / max(dur, 0.1)))
        shape = np.maximum(0, 1 - np.abs(idx - position) / 1.5)
        halo = np.maximum(0, 1 - np.abs(idx - position) / 3.2) * 0.12
        level = attack * release * bow * (0.55 + velocity / 160)
        out += (shape + halo)[:, None] * np.asarray(COLORS[part]) * level
    # A restrained center star resolves the closing chord, then fades into rest.
    if 160 <= t < 168:
        star = max(0, 1 - abs(t - 164) / 4) * 0.35
        out += np.maximum(0, 1 - np.abs(idx - (n - 1) / 2) / 2)[:, None] * np.array((150, 125, 75)) * star
    fade = min(1.0, t / 1.5, (DURATION - t) / 4)
    return np.clip(out * max(0, fade) * params["glow"], 0, 255).astype(np.uint8)
'''


def build(destination, soundfont, make_preview=True):
    if destination.exists():
        raise ValueError('output exists; choose a new output directory')
    notes, sections, duration = compose()
    destination.parent.mkdir(parents=True, exist_ok=True)
    source = animation_source(notes, duration)
    namespace = {}
    exec(compile(source, '<christmas-cello-score>', 'exec'), namespace)
    sdk = SDK(100)
    with tempfile.TemporaryDirectory(dir=destination.parent, prefix='.cello-build-') as tmp:
        stage = Path(tmp) / 'bundle'
        stage.mkdir()
        audio = renderer.synthesize(notes, duration, stage, soundfont, 'backdrop',
                                    programs=PROGRAMS, pans=PANS)
        rms = float(np.sqrt(np.mean(audio * audio)))
        peak = float(np.max(np.abs(audio)))
        audio *= min(0.028 / max(rms, 1e-9), 0.22 / max(peak, 1e-9))
        fade = np.minimum(1, np.minimum(np.arange(duration) / (1.5 * RATE),
                                       (duration - 1 - np.arange(duration)) / (4 * RATE)))
        audio *= fade[:, None]
        renderer.save_wav(stage / 'backdrop.wav', audio)
        frames = np.empty((math.ceil(duration * FPS / RATE), 100, 3), np.uint8)
        for i in range(len(frames)):
            frames[i] = namespace['render'](i / FPS, 1 / FPS, 100, sdk, {'glow': 1.0})
        np.save(stage / 'lights.npy', frames)
        samples = []
        for instrument in ('cello_1', 'cello_2'):
            for pitch in (48, 52, 55):
                name = f'{instrument}_{pitch}'
                sample = renderer.synthesize([renderer.Note(0, 1.1, pitch, 52, instrument)],
                                             RATE * 4, stage, soundfont, name,
                                             programs=PROGRAMS, pans=PANS)
                sample *= min(16, 0.4 / max(float(np.max(np.abs(sample))), 1e-9))
                sample[-RATE // 4:] *= np.linspace(1, 0, RATE // 4)[:, None]
                renderer.save_wav(stage / f'{name}.wav', sample)
                samples.append(dict(id=name, instrument=instrument, pitch=pitch, file=f'{name}.wav'))
        meta = dict(version=1, name=destination.name, title='Christmas Cello Quartet',
                    sample_rate=RATE, fps=FPS, num_leds=100, duration_samples=duration,
                    audio='backdrop.wav', lights='lights.npy', sections=sections, samples=samples,
                    notes=[vars(n) for n in notes],
                    provenance=dict(melody='Silent Night (traditional, public domain)',
                                    programs=PROGRAMS, pans=PANS,
                                    soundfont_sha256=hashlib.sha256(soundfont.read_bytes()).hexdigest(),
                                    builder_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest()))
        (stage / 'manifest.json').write_text(json.dumps(meta, indent=2) + '\n')
        (stage / 'light_score.py').write_text(source)
        load_bundle(stage)
        stage.rename(destination)
    animation = ROOT / 'animations' / 'christmas_cello_quartet.py'
    if animation.exists() and animation.read_text() != source:
        raise ValueError('light-score file already exists with different content')
    animation.write_text(source)
    bundle = load_bundle(destination)
    archive = destination.with_suffix('.zip')
    with zipfile.ZipFile(archive, 'w', zipfile.ZIP_DEFLATED) as z:
        for path in sorted(destination.iterdir()):
            z.write(path, path.name)
    report = dict(name=bundle.name, duration_s=duration / RATE, voices=dict(Counter(n.instrument for n in notes)),
                  peak=float(np.max(np.abs(bundle.audio))), rms=float(np.sqrt(np.mean(bundle.audio ** 2))),
                  archive_bytes=archive.stat().st_size, note_count=len(notes),
                  rms_by_section=[dict(name=s['name'], rms=float(np.sqrt(np.mean(
                      bundle.audio[s['start']:s['end']] ** 2)))) for s in sections])
    (destination.parent / f'{destination.name}_levels.json').write_text(json.dumps(report, indent=2) + '\n')
    print(json.dumps(report, indent=2), flush=True)
    if make_preview:
        print(renderer.preview(bundle, destination.parent, stimuli=[]), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--soundfont', type=Path, required=True)
    parser.add_argument('--out', type=Path, default=ROOT / 'music' / 'out' / 'christmas_cello_quartet')
    parser.add_argument('--no-preview', action='store_true')
    args = parser.parse_args()
    if not args.soundfont.is_file():
        parser.error('soundfont missing')
    build(args.out.resolve(), args.soundfont.resolve(), not args.no_preview)
