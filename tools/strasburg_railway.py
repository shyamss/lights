#!/usr/bin/env python3
"""Compose an original pastoral steam-railway journey."""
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

BPM = 96
BEAT = 60 / BPM
PROGRAMS = {'guitar': 24, 'fiddle': 40, 'harmonica': 22, 'piano': 0,
            'bass': 32, 'woodblock': 115, 'flute': 73, 'vibraphone': 11}
PANS = {'guitar': 35, 'fiddle': 82, 'harmonica': 57, 'piano': 74,
        'bass': 60, 'woodblock': 64, 'flute': 90, 'vibraphone': 44}
# G, C, G, D, Em, C, D, G: a rolling eight-bar countryside phrase.
CHORDS = [(55,59,62,43), (55,60,64,36), (55,59,62,43), (54,57,62,38),
          (55,59,64,40), (55,60,64,36), (54,57,62,38), (55,59,62,43)]
THEME = [
    [(67,1), (71,.5), (74,.5), (76,1), (74,1)],
    [(72,1.5), (71,.5), (69,1), (67,1)],
    [(67,.5), (69,.5), (71,1), (74,1.5), (71,.5)],
    [(69,2), (66,1), (62,1)],
    [(64,1), (67,1), (71,1.5), (69,.5)],
    [(67,1.5), (64,.5), (60,1), (64,1)],
    [(66,1), (69,.5), (72,.5), (74,1), (69,1)],
    [(71,1), (69,.5), (67,.5), (67,1.5)],
]


def compose():
    notes, sections = [], []
    def add(beat, length, pitch, velocity, instrument, gate=.86):
        notes.append(renderer.Note(beat * BEAT, length * BEAT * gate,
                                   pitch, int(velocity), instrument))
    blocks = [('Morning at the depot',16,'station'), ('All aboard',32,'depart'),
              ('Lancaster fields',48,'fields'), ('Over the trestle',32,'bridge'),
              ('Orchard afternoon',32,'orchard'), ('The homeward train',32,'return'),
              ('Back at Strasburg',16,'arrival')]
    cursor = 0
    for label, beats, kind in blocks:
        sections.append(dict(start=round(cursor*BEAT*renderer.RATE),
                             end=round((cursor+beats)*BEAT*renderer.RATE),
                             name=label,bpm=BPM,instrument='vibraphone',pitches=[67,71,74]))
        for bar in range(beats//4):
            at = cursor + bar*4
            root, third, fifth, low = CHORDS[bar%8]
            if kind == 'arrival' and bar >= 2:
                root, third, fifth, low = CHORDS[7]
            softness = .84 if kind in ('station','orchard','arrival') else 1
            for k in range(4):
                add(at+k,.16,60 if k%2==0 else 65,(35 if k%4==0 else 29)*softness,'woodblock')
                if k in (0,2):
                    add(at+k,1.35,low if k==0 else low+7,44*softness,'bass')
                # Soft paired guitar strokes evoke wheels without a harsh chuff.
                for pitch in (root,third,fifth):
                    add(at+k+.08,.38,pitch,32*softness,'guitar')
                add(at+k+.66,.25,(root,third,fifth,third)[k]+12,29*softness,'guitar')
            if kind in ('depart','fields','return'):
                lead = 'fiddle' if kind != 'depart' and (bar//4)%2==0 else 'harmonica'
                pos = at
                for pitch,length in THEME[bar%8]:
                    add(pos,length,pitch,49 if lead=='fiddle' else 44,lead,gate=.92)
                    pos += length
                if bar%4==3:
                    add(at+2.5,.4,third+12,35,'piano')
                    add(at+3.25,.5,fifth+12,34,'piano')
            elif kind == 'bridge':
                for k,pitch in enumerate((root+12,third+12,fifth+12,third+12)):
                    add(at+k,.85,pitch,44,'piano')
                add(at,3.5,third+12,39,'fiddle',gate=.98)
                if bar%4==0:
                    add(at+.5,1.6,fifth+24,31,'flute',gate=.98)
            elif kind == 'orchard':
                pos = at
                for pitch,length in THEME[(bar+4)%8]:
                    add(pos,length,pitch-12,44,'harmonica',gate=.94)
                    pos += length
                for k,pitch in enumerate((root,third,fifth,third)):
                    add(at+k+.5,.65,pitch+12,34,'piano')
            elif kind == 'station':
                add(at,2.8,root+12,40,'piano')
                add(at+2,1.7,third+12,39,'piano')
                if bar in (1,3):
                    add(at,.8,74,31,'flute',gate=1)
                    add(at+1,1.5,71,30,'flute',gate=1)
            elif bar < 3:
                for k,pitch in enumerate((74,71,69,67)):
                    add(at+k,.9,pitch,42,'harmonica')
        cursor += beats
    for pitch,inst,velocity in ((67,'harmonica',40),(59,'fiddle',41),(74,'piano',36),(79,'vibraphone',28)):
        add(204,3.7,pitch,velocity,inst,gate=1)
    duration = round((cursor*BEAT+4)*renderer.RATE)
    sections[-1]['end'] = duration
    return sorted(notes,key=lambda n:(n.t,n.instrument,n.pitch)),sections,duration

def build(destination, soundfont, make_preview=True, volume=.75):
    if destination.exists():
        raise ValueError('output exists; choose a new bundle name')
    animation = ROOT / 'animations/strasburg_railway.py'
    code = animation.read_text()
    report = static_check(code)
    if not report.ok:
        raise ValueError('; '.join(report.errors))
    if report.meta['name'] != destination.name:
        raise ValueError('animation and bundle names must match')
    spec = importlib.util.spec_from_file_location('railway_visual', animation)
    visual = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(visual)
    notes, sections, duration = compose()
    if abs(visual.MUSICAL_CONTEXT['duration'] - duration / renderer.RATE) > 1 / renderer.RATE:
        raise ValueError('visual and musical timelines differ in length')
    destination.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=destination.parent, prefix='.strasburg-') as tmp:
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
        for pitch in (67, 71, 74):
            name = f'vibraphone_{pitch}'
            sample = renderer.synthesize([renderer.Note(0, .35, pitch, 48, 'vibraphone')],
                                         renderer.RATE * 4, stage, soundfont, name,
                                         programs=PROGRAMS, pans=PANS)
            sample *= min(16, .4 / max(float(np.max(np.abs(sample))), 1e-9))
            sample[-renderer.RATE // 4:] *= np.linspace(1, 0, renderer.RATE // 4)[:, None]
            renderer.save_wav(stage / f'{name}.wav', sample)
            samples.append(dict(id=name, instrument='vibraphone', pitch=pitch, file=f'{name}.wav'))
        manifest = dict(version=1, name=destination.name, title='Strasburg Railway',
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
    parser.add_argument('--out', type=Path, default=ROOT / 'music/out/strasburg_railway')
    parser.add_argument('--preview-volume', type=float, default=.75)
    parser.add_argument('--no-preview', action='store_true')
    args = parser.parse_args()
    if not args.soundfont.is_file():
        parser.error('soundfont missing')
    build(args.out.resolve(), args.soundfont.resolve(), not args.no_preview, args.preview_volume)
