#!/usr/bin/env python3
"""Build the original daytime Christmas piece Snow Bells and Icicle Suns."""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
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
from lightsd.validate import static_check

BPM = 112
BEAT = 60 / BPM
PROGRAMS = {'celesta': 8, 'glockenspiel': 9, 'marimba': 12,
            'pizzicato': 45, 'bass': 32, 'flute': 73}
PANS = {'celesta': 38, 'glockenspiel': 91, 'marimba': 52,
        'pizzicato': 76, 'bass': 64, 'flute': 68}
SCALE = {1, 2, 4, 6, 7, 9, 11}
# Chord root, third, fifth, and bass: D / Bm / G / A / D/F# / Em / A / D.
PROGRESSION = [(50, 54, 57, 38), (47, 50, 54, 35), (43, 47, 50, 43), (45, 49, 52, 40),
               (50, 54, 57, 42), (52, 55, 59, 40), (45, 49, 52, 45), (50, 54, 57, 38)]
SHADE = [PROGRESSION[i] for i in (1, 2, 4, 3, 5, 2, 6, 7)]


def in_key(pitch):
    return min((p for p in range(pitch - 1, pitch + 2) if p % 12 in SCALE), key=lambda p: (abs(p - pitch), -p))


def compose():
    notes, sections = [], []

    def add(beat, length, pitch, velocity, instrument, gate=0.88):
        notes.append(renderer.Note(beat * BEAT, length * BEAT * gate,
                                   in_key(pitch), int(velocity), instrument))

    def accompaniment(origin, bars, kind):
        progression = SHADE if kind == 'shade' else PROGRESSION
        for bar in range(bars):
            root, third, fifth, low = progression[bar % len(progression)]
            start = origin + bar * 4
            if kind == 'outro':
                root, third, fifth, low = [PROGRESSION[i] for i in (5, 6, 7, 7)][bar]
            soft = 0.8 if kind in ('intro', 'icicles', 'shade') else 1.0
            for at, pitch in ((0, low), (2, in_key(low + 7))):
                add(start + at, .8, pitch, 60 * soft, 'bass')
            for at in (.5, 2.5):
                for pitch in (root + 12, third + 12, fifth + 12):
                    add(start + at, .4, pitch, 44 * soft, 'pizzicato')
            pattern = (root + 12, fifth + 12, third + 12, root + 24, fifth + 12)
            for k, at in enumerate((0, .75, 1.5, 2.5, 3.25)):
                add(start + at, .42, pattern[k], (50 + (k % 2) * 4) * soft, 'marimba')

    def bells(origin, bars, variation=False, finale=False):
        motif = [(0, .5, 0), (.5, .5, 1), (1, .75, 2), (1.75, .25, 1),
                 (2, .5, 3), (2.5, .5, 0), (3, 1, 4)]
        for bar in range(bars):
            root, third, fifth, _ = PROGRESSION[bar % 8]
            start = origin + bar * 4
            pitches = [root + 24, third + 24, fifth + 24, root + 26, in_key(root + 23)]
            lead = 'celesta' if (bar // 4 + int(variation)) % 2 == 0 else 'glockenspiel'
            for k, (at, length, degree) in enumerate(motif):
                if bar % 4 == 3 and k >= 5:
                    continue
                pitch = pitches[degree]
                if variation and k in (1, 4):
                    pitch = in_key(pitch + 2)
                add(start + at, length, pitch, (62 if lead == 'celesta' else 53) + k % 3,
                    lead, gate=0.8)
            if bar % 4 == 3:
                reply = 'glockenspiel' if lead == 'celesta' else 'celesta'
                add(start + 2.5, .5, root + 26, 52, reply)
                add(start + 3, 1, root + 24, 56, reply)
            if finale and bar % 2 == 0:
                add(start + 3.5, .5, fifth + 24, 45, 'flute')

    blocks = [('Morning glass', 16, 'intro'), ('Snow bells', 64, 'theme'),
              ('Icicle suns', 32, 'icicles'), ('Sunlit return', 64, 'return'),
              ('Blue crystal shade', 32, 'shade'), ('Christmas sun parade', 64, 'finale'),
              ('A pocketful of sunlight', 16, 'outro')]
    cursor = 0
    for label, beats, kind in blocks:
        sections.append(dict(start=round(cursor * BEAT * renderer.RATE),
                             end=round((cursor + beats) * BEAT * renderer.RATE),
                             name=label, bpm=BPM, instrument='celesta', pitches=[74, 78, 81]))
        bars = beats // 4
        accompaniment(cursor, bars, kind)
        if kind == 'intro':
            for bar in range(bars):
                for at, pitch in ((0, 74), (1.5, 78), (3, 81)):
                    add(cursor + bar * 4 + at, .5, pitch, 45 + bar * 3, 'celesta')
        elif kind in ('theme', 'return', 'finale'):
            bells(cursor, bars, variation=kind != 'theme', finale=kind == 'finale')
        elif kind in ('icicles', 'shade'):
            progression = SHADE if kind == 'shade' else PROGRESSION
            for bar in range(bars):
                root, third, fifth, _ = progression[bar % 8]
                for at, length, pitch in [(0, 1.5, root + 24), (1.5, .5, root + 26),
                                          (2, 1, third + 24), (3, .7, fifth + 24)]:
                    add(cursor + bar * 4 + at, length, pitch, 56, 'flute', gate=.94)
                add(cursor + bar * 4 + 3.75, .25, third + 24, 44, 'glockenspiel')
        else:
            for bar, pitches in enumerate(((76, 79, 83), (73, 76, 81), (74, 78, 81))):
                for k, pitch in enumerate(pitches):
                    add(cursor + bar * 4 + k, .75, pitch, 51, 'celesta')
            add(cursor + 12, 3.7, 74, 58, 'celesta', gate=1)
            add(cursor + 12, 3.5, 62, 51, 'flute', gate=1)
        cursor += beats
    duration = round((cursor * BEAT + 4) * renderer.RATE)
    sections[-1]['end'] = duration
    return sorted(notes, key=lambda n: (n.t, n.instrument, n.pitch)), sections, duration


def build(destination, soundfont, make_preview=True, volume=.75):
    if destination.exists():
        raise ValueError('output exists; choose a new bundle name')
    animation = ROOT / 'animations/snow_bells_icicle_suns.py'
    code = animation.read_text()
    report = static_check(code)
    if not report.ok:
        raise ValueError('; '.join(report.errors))
    if report.meta['name'] != destination.name:
        raise ValueError('animation and bundle names must match')
    spec = importlib.util.spec_from_file_location('snow_bells_visual', animation)
    visual = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(visual)
    notes, sections, duration = compose()
    if abs(visual.MUSICAL_CONTEXT['duration'] - duration / renderer.RATE) > 1 / renderer.RATE:
        raise ValueError('visual and musical timelines differ in length')
    destination.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=destination.parent, prefix='.snow-bells-') as tmp:
        stage = Path(tmp) / 'bundle'
        stage.mkdir()
        audio = renderer.synthesize(notes, duration, stage, soundfont, 'backdrop', programs=PROGRAMS, pans=PANS)
        centers, gains = [], []
        for section in sections:
            part = audio[section['start']:section['end']]
            rms = float(np.sqrt(np.mean(part * part)))
            centers.append((section['start'] + section['end']) / 2)
            gains.append(np.clip(.032 / max(rms, 1e-6), .5, 32))
        audio *= np.interp(np.arange(duration), centers, gains)[:, None]
        audio *= min(1, .22 / max(float(np.max(np.abs(audio))), 1e-9))
        fade = np.minimum(1, np.minimum(np.arange(duration) / renderer.RATE,
                                       (duration - 1 - np.arange(duration)) / (4 * renderer.RATE)))
        audio *= fade[:, None]
        renderer.save_wav(stage / 'backdrop.wav', audio)
        sdk = SDK(100)
        frames = np.empty((int(np.ceil(duration * renderer.FPS / renderer.RATE)), 100, 3), np.uint8)
        for i in range(len(frames)):
            frames[i] = visual.render(i / renderer.FPS, 1 / renderer.FPS, 100, sdk, visual.PARAMS)
        np.save(stage / 'lights.npy', frames)
        samples = []
        for pitch in (74, 78, 81):
            name = f'celesta_{pitch}'
            sample = renderer.synthesize([renderer.Note(0, .35, pitch, 58, 'celesta')],
                                         renderer.RATE * 4, stage, soundfont, name,
                                         programs=PROGRAMS, pans=PANS)
            sample *= min(16, .4 / max(float(np.max(np.abs(sample))), 1e-9))
            sample[-renderer.RATE // 4:] *= np.linspace(1, 0, renderer.RATE // 4)[:, None]
            renderer.save_wav(stage / f'{name}.wav', sample)
            samples.append(dict(id=name, instrument='celesta', pitch=pitch, file=f'{name}.wav'))
        manifest = dict(version=1, name=destination.name, title='Snow Bells and Icicle Suns',
                        sample_rate=renderer.RATE, fps=renderer.FPS, num_leds=100,
                        duration_samples=duration, audio='backdrop.wav', lights='lights.npy',
                        sections=sections, samples=samples, score='score.json', note_count=len(notes),
                        visual_score=dict(independent=True, cues=visual.LIGHT_SCORE,
                                          musical_context=visual.MUSICAL_CONTEXT,
                                          source_sha256=hashlib.sha256(code.encode()).hexdigest()),
                        provenance=dict(original_composition=True, programs=PROGRAMS, pans=PANS,
                                        soundfont_sha256=hashlib.sha256(soundfont.read_bytes()).hexdigest(),
                                        builder_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest()))
        (stage / 'manifest.json').write_text(json.dumps(manifest, indent=2) + '\n')
        (stage / 'score.json').write_text(json.dumps([vars(n) for n in notes], indent=2) + '\n')
        (stage / 'light_score.py').write_text(code)
        load_bundle(stage)
        stage.rename(destination)
    bundle = load_bundle(destination)
    archive = destination.with_suffix('.zip')
    with zipfile.ZipFile(archive, 'w', zipfile.ZIP_DEFLATED) as output:
        for path in sorted(destination.iterdir()):
            output.write(path, path.name)
    levels = dict(title=bundle.manifest['title'], bpm=BPM, duration_s=duration / renderer.RATE,
                  note_count=len(notes), peak=float(np.max(np.abs(bundle.audio))),
                  rms=float(np.sqrt(np.mean(bundle.audio ** 2))), archive_bytes=archive.stat().st_size,
                  sections=[dict(name=s['name'], rms=float(np.sqrt(np.mean(bundle.audio[s['start']:s['end']] ** 2))))
                            for s in sections])
    (destination.parent / f'{destination.name}_levels.json').write_text(json.dumps(levels, indent=2) + '\n')
    print(json.dumps(levels, indent=2), flush=True)
    if make_preview:
        print(renderer.preview(bundle, destination.parent, stimuli=[], volume=volume), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--soundfont', type=Path, required=True)
    parser.add_argument('--out', type=Path, default=ROOT / 'music/out/snow_bells_icicle_suns')
    parser.add_argument('--preview-volume', type=float, default=.75)
    parser.add_argument('--no-preview', action='store_true')
    args = parser.parse_args()
    if not args.soundfont.is_file():
        parser.error('soundfont missing')
    build(args.out.resolve(), args.soundfont.resolve(), not args.no_preview, args.preview_volume)
