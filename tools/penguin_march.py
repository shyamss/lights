#!/usr/bin/env python3
"""Compose an original two-step woodwind march for the penguin light story."""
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

BPM = 104
BEAT = 60 / BPM
PROGRAMS = {'bassoon': 70, 'clarinet': 71, 'pizzicato': 45,
            'tuba': 58, 'woodblock': 115, 'glockenspiel': 9}
PANS = {'bassoon': 42, 'clarinet': 82, 'pizzicato': 60,
        'tuba': 58, 'woodblock': 64, 'glockenspiel': 94}
SCALE = {0, 2, 3, 5, 7, 9, 10}
PROGRESSION = [(46, 50, 53, 34), (41, 45, 48, 41), (39, 43, 46, 39), (41, 45, 48, 41),
               (46, 50, 53, 34), (43, 46, 50, 43), (41, 45, 48, 41), (46, 50, 53, 34)]
HUDDLE = [PROGRESSION[i] for i in (5, 2, 0, 1, 5, 2, 6, 7)]
THEME = [
    [(70, .5), (74, .5), (72, .5), (70, .5)],
    [(69, .5), (67, .5), (65, 1)],
    [(67, .75), (70, .25), (72, .5), (74, .5)],
    [(72, .5), (70, .5), (69, 1)],
    [(70, .5), (74, .5), (77, .75), (74, .25)],
    [(75, .5), (74, .5), (72, .5), (70, .5)],
    [(69, .5), (72, .5), (65, .5), (69, .5)],
    [(70, 1.5)],
]


def compose():
    notes, sections = [], []

    def add(beat, length, pitch, velocity, instrument, gate=.8):
        notes.append(renderer.Note(beat * BEAT, length * BEAT * gate,
                                   pitch, int(velocity), instrument))

    blocks = [('First footprints', 8, 'intro'), ('The long blue line', 48, 'theme'),
              ('Across the ice', 32, 'ice'), ('Waddle and answer', 48, 'answer'),
              ('The huddle', 32, 'huddle'), ('Belly-slide boulevard', 32, 'slide'),
              ('Homeward procession', 48, 'home'), ('Together at last', 8, 'coda')]
    cursor = 0
    for label, beats, kind in blocks:
        sections.append(dict(start=round(cursor * BEAT * renderer.RATE),
                             end=round((cursor + beats) * BEAT * renderer.RATE),
                             name=label, bpm=BPM, instrument='glockenspiel', pitches=[70, 74, 77]))
        for bar in range(beats // 2):
            start = cursor + bar * 2
            progression = HUDDLE if kind == 'huddle' else PROGRESSION
            root, third, fifth, low = progression[bar % 8]
            if kind == 'coda':
                root, third, fifth, low = [PROGRESSION[i] for i in (2, 6, 7, 7)][bar]
            soft = .78 if kind == 'huddle' else (.87 if kind in ('intro', 'ice') else 1)
            for step in (0, 1):
                add(start + step, .64, low if step == 0 else low + 7, 47 * soft, 'tuba')
                add(start + step, .22, 60 if step == 0 else 65, (42 if step == 0 else 35) * soft, 'woodblock')
            for offbeat in (.5, 1.5):
                for pitch in (root + 12, third + 12, fifth + 12):
                    add(start + offbeat, .3, pitch, 40 * soft, 'pizzicato')
            if kind in ('theme', 'answer', 'home'):
                lead = 'clarinet' if (bar // 8) % 2 == 0 else 'bassoon'
                if kind == 'answer':
                    lead = 'bassoon' if bar % 4 < 2 else 'clarinet'
                shift = -12 if lead == 'bassoon' else 0
                at = start
                for k, (pitch, length) in enumerate(THEME[bar % 8]):
                    if kind == 'home' and bar % 8 in (0, 4) and k == 2:
                        pitch = 77 if bar % 8 == 4 else 75
                    add(at, length, pitch + shift, 58 + k % 2, lead)
                    at += length
                if bar % 4 == 3:
                    add(start + 1.5, .35, fifth + 36, 39, 'glockenspiel')
            elif kind == 'intro':
                add(start, .75, root + 12, 49, 'bassoon')
                add(start + 1, .7, third + 12, 49, 'bassoon')
            elif kind == 'ice':
                pitches = (root + 24, third + 24, fifth + 24, third + 24)
                add(start, .85, pitches[bar % 4], 53, 'clarinet', gate=.94)
                add(start + 1, .8, pitches[(bar + 1) % 4], 51, 'clarinet', gate=.94)
                if bar % 2:
                    add(start + 1.5, .35, root + 36, 37, 'glockenspiel')
            elif kind == 'huddle':
                add(start, 1.8, third + 12, 48, 'bassoon', gate=.98)
                if bar % 2 == 0:
                    add(start + .5, 1.2, root + 24, 43, 'clarinet', gate=.95)
            elif kind == 'slide':
                if bar % 4 < 2:
                    run = (77, 75, 74, 72, 70, 69, 67, 65)
                    for k in range(8):
                        add(start + k * .25, .23, run[k], 49, 'clarinet')
                else:
                    add(start, .75, root + 12, 56, 'bassoon')
                    add(start + 1, .75, fifth + 12, 53, 'bassoon')
            elif bar < 2:
                for k, pitch in enumerate((third + 24, fifth + 24)):
                    add(start + k, .7, pitch, 50, 'clarinet')
        cursor += beats
    add(252, 3.5, 70, 53, 'clarinet', gate=1)
    add(252, 3.25, 58, 49, 'bassoon', gate=1)
    add(252, 3.3, 82, 34, 'glockenspiel', gate=1)
    duration = round((cursor * BEAT + 4) * renderer.RATE)
    sections[-1]['end'] = duration
    return sorted(notes, key=lambda n: (n.t, n.instrument, n.pitch)), sections, duration

def build(destination, soundfont, make_preview=True, volume=.75):
    if destination.exists():
        raise ValueError('output exists; choose a new bundle name')
    animation = ROOT / 'animations/march_of_the_penguins.py'
    code = animation.read_text()
    report = static_check(code)
    if not report.ok:
        raise ValueError('; '.join(report.errors))
    if report.meta['name'] != destination.name:
        raise ValueError('animation and bundle names must match')
    spec = importlib.util.spec_from_file_location('penguin_visual', animation)
    visual = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(visual)
    notes, sections, duration = compose()
    if abs(visual.MUSICAL_CONTEXT['duration'] - duration / renderer.RATE) > 1 / renderer.RATE:
        raise ValueError('visual and musical timelines differ in length')
    destination.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=destination.parent, prefix='.penguin-march-') as tmp:
        stage = Path(tmp) / 'bundle'
        stage.mkdir()
        audio = renderer.synthesize(notes, duration, stage, soundfont, 'backdrop', programs=PROGRAMS, pans=PANS)
        centers, gains = [], []
        for section in sections:
            part = audio[section['start']:section['end']]
            rms = float(np.sqrt(np.mean(part * part)))
            centers.append((section['start'] + section['end']) / 2)
            gains.append(np.clip(.029 / max(rms, 1e-6), .5, 32))
        audio *= np.interp(np.arange(duration), centers, gains)[:, None]
        audio *= min(1, .20 / max(float(np.max(np.abs(audio))), 1e-9))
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
        for pitch in (70, 74, 77):
            name = f'glockenspiel_{pitch}'
            sample = renderer.synthesize([renderer.Note(0, .35, pitch, 48, 'glockenspiel')],
                                         renderer.RATE * 4, stage, soundfont, name,
                                         programs=PROGRAMS, pans=PANS)
            sample *= min(16, .4 / max(float(np.max(np.abs(sample))), 1e-9))
            sample[-renderer.RATE // 4:] *= np.linspace(1, 0, renderer.RATE // 4)[:, None]
            renderer.save_wav(stage / f'{name}.wav', sample)
            samples.append(dict(id=name, instrument='glockenspiel', pitch=pitch, file=f'{name}.wav'))
        manifest = dict(version=1, name=destination.name, title='March of the Penguins',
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
    parser.add_argument('--out', type=Path, default=ROOT / 'music/out/march_of_the_penguins')
    parser.add_argument('--preview-volume', type=float, default=.75)
    parser.add_argument('--no-preview', action='store_true')
    args = parser.parse_args()
    if not args.soundfont.is_file():
        parser.error('soundfont missing')
    build(args.out.resolve(), args.soundfont.resolve(), not args.no_preview, args.preview_volume)
