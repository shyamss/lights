#!/usr/bin/env python3
"""Compose an original neoclassical electronic fire symphony."""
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

BPM = 108
BEAT = 60 / BPM
PROGRAMS = {'piano': 0, 'strings': 48, 'cello': 42, 'horn': 60,
            'arpeggio': 81, 'pad': 89, 'bass': 38, 'celesta': 8}
PANS = {'piano': 38, 'strings': 82, 'cello': 45, 'horn': 70,
        'arpeggio': 88, 'pad': 56, 'bass': 64, 'celesta': 30}
CHORDS = [(50,53,57,38),(50,53,58,34),(48,53,57,41),(48,52,55,36),
          (50,55,58,31),(50,53,57,38),(49,52,57,33),(50,53,57,38)]
THEME = [
    [(74,1.5),(69,.5),(74,1),(76,1)],
    [(77,1),(74,.5),(70,.5),(69,2)],
    [(72,.5),(74,.5),(77,1),(76,1),(72,1)],
    [(76,1.5),(72,.5),(67,2)],
    [(74,1),(79,1),(77,1.5),(74,.5)],
    [(77,.5),(76,.5),(74,1),(69,2)],
    [(73,1),(76,1),(81,1),(79,.5),(76,.5)],
    [(77,1),(76,.5),(74,.5),(74,1.5)],
]


def compose():
    notes, sections = [], []
    def add(beat,length,pitch,velocity,instrument,gate=.9):
        notes.append(renderer.Note(beat*BEAT,length*BEAT*gate,pitch,int(velocity),instrument))
    blocks=[('I. The first ember',16,'ember'),('II. Procession of sparks',48,'march'),
            ('III. Arches of flame',48,'arches'),('IV. Glass and ash',32,'glass'),
            ('V. Counterfire',48,'counterfire'),('VI. The molten crown',48,'crown'),
            ('VII. Return to the hearth',32,'return'),('VIII. Gold from the ashes',16,'coda')]
    cursor=0
    for label,beats,kind in blocks:
        sections.append(dict(start=round(cursor*BEAT*renderer.RATE),
                             end=round((cursor+beats)*BEAT*renderer.RATE),name=label,
                             bpm=BPM,instrument='celesta',pitches=[74,77,81]))
        for bar in range(beats//4):
            at=cursor+bar*4
            root,third,fifth,low=CHORDS[bar%8]
            if kind=='return' and bar>=4:
                root,third,fifth,low=[(50,54,57,38),(50,55,59,31),(49,52,57,33),(50,54,57,38)][bar%4]
            if kind=='coda':
                root,third,fifth,low=[(50,55,59,31),(49,52,57,33),(50,54,57,38),(50,54,57,38)][bar]
            quiet=kind in ('ember','glass','coda')
            for k in range(4):
                add(at+k,.5,low,37 if quiet else 44,'bass')
                add(at+k,.65,(root,third,fifth,third)[k]+12,43 if quiet else 47,'piano')
            if kind!='ember' or bar>=2:
                for pitch in (root,third,fifth):
                    add(at,3.8,pitch+12,34 if quiet else 40,'strings',gate=.98)
                add(at,1.85,root-12,42,'cello',gate=.98)
                add(at+2,1.85,fifth-12,40,'cello',gate=.98)
            if kind in ('arches','crown','return') and bar%4 in (0,2):
                add(at,3.5,third,43,'horn',gate=.98)
                add(at,3.5,fifth,37,'horn',gate=.98)
            if kind in ('glass','return','coda'):
                add(at,3.7,root+12,29,'pad',gate=.98)
            pos=at
            if kind not in ('ember','glass') and not (kind=='coda' and bar==3):
                lead='cello' if kind=='counterfire' and bar%4<2 else 'piano'
                for pitch,length in THEME[bar%8]:
                    if kind in ('return','coda') and third==54 and pitch in (77,65): pitch+=1
                    add(pos,length,pitch-(12 if lead=='cello' else 0),51 if lead=='piano' else 50,lead,gate=.96)
                    pos+=length
            if kind=='glass':
                for k,pitch in enumerate((fifth+24,third+24,root+24)):
                    add(at+k*1.25,.95,pitch,32,'celesta',gate=.95)
            elif kind!='coda' or bar<3:
                density=4 if quiet else 8
                for k in range(density):
                    pitch=(root,third,fifth,third)[k%4]+24
                    add(at+k*4/density,.24,pitch,29 if quiet else 35,'arpeggio',gate=.72)
            if bar%4==3 and kind not in ('glass','coda'):
                add(at+3.5,.4,fifth+24,30,'celesta')
        cursor+=beats
    for pitch,inst,velocity in ((74,'piano',48),(66,'strings',39),(57,'horn',38),(50,'cello',44),(86,'celesta',29)):
        add(284,3.8,pitch,velocity,inst,gate=1)
    duration=round((cursor*BEAT+4)*renderer.RATE)
    sections[-1]['end']=duration
    return sorted(notes,key=lambda n:(n.t,n.instrument,n.pitch)),sections,duration


def electronic_layer(audio, notes):
    # Deterministic electronic drums and a dotted-eighth echo under the orchestra.
    rng=np.random.default_rng(108)
    kick_t=np.arange(round(.22*renderer.RATE))/renderer.RATE
    phase=2*np.pi*(46*kick_t+54*.026*(1-np.exp(-kick_t/.026)))
    kick=np.sin(phase)*np.exp(-kick_t*23)*np.minimum(1,kick_t/.003)*.055
    hat_t=np.arange(round(.045*renderer.RATE))/renderer.RATE
    noise=rng.normal(size=len(hat_t))
    hat=(noise-np.roll(noise,1))*np.exp(-hat_t*110)*.005
    for beat in range(288):
        softness=.65 if beat<16 or 112<=beat<144 or beat>=272 else 1
        start=round(beat*BEAT*renderer.RATE)
        audio[start:start+len(kick)]+=kick[:,None]*softness
        start=round((beat+.5)*BEAT*renderer.RATE)
        audio[start:start+len(hat)]+=hat[:,None]*softness
    echo=np.zeros_like(audio)
    for note in notes:
        if note.instrument!='arpeggio': continue
        length=round(.19*renderer.RATE)
        t=np.arange(length)/renderer.RATE
        frequency=440*2**((note.pitch-69)/12)
        wave=sum(np.sin(2*np.pi*frequency*h*t)/h**2 for h in (1,2,3,4))
        wave*=np.minimum(1,t/.006)*np.exp(-t*24)*.008
        start=round((note.t+.75*BEAT)*renderer.RATE)
        end=min(len(audio),start+length)
        echo[start:end,0]+=wave[:end-start]*.65
        echo[start:end,1]+=wave[:end-start]
    audio+=echo
    return audio

def build(destination, soundfont, make_preview=True, volume=.75):
    if destination.exists():
        raise ValueError('output exists; choose a new bundle name')
    animation = ROOT / 'animations/the_fire_march.py'
    code = animation.read_text()
    report = static_check(code)
    if not report.ok:
        raise ValueError('; '.join(report.errors))
    if report.meta['name'] != destination.name:
        raise ValueError('animation and bundle names must match')
    spec = importlib.util.spec_from_file_location('fire_visual', animation)
    visual = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(visual)
    notes, sections, duration = compose()
    if abs(visual.MUSICAL_CONTEXT['duration'] - duration / renderer.RATE) > 1 / renderer.RATE:
        raise ValueError('visual and musical timelines differ in length')
    destination.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=destination.parent, prefix='.fire-march-') as tmp:
        stage = Path(tmp) / 'bundle'
        stage.mkdir()
        audio = renderer.synthesize(notes, duration, stage, soundfont, 'backdrop', programs=PROGRAMS, pans=PANS)
        audio = electronic_layer(audio, notes)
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
        for pitch in (74, 77, 81):
            name = f'celesta_{pitch}'
            sample = renderer.synthesize([renderer.Note(0, .35, pitch, 48, 'celesta')],
                                         renderer.RATE * 4, stage, soundfont, name,
                                         programs=PROGRAMS, pans=PANS)
            sample *= min(16, .4 / max(float(np.max(np.abs(sample))), 1e-9))
            sample[-renderer.RATE // 4:] *= np.linspace(1, 0, renderer.RATE // 4)[:, None]
            renderer.save_wav(stage / f'{name}.wav', sample)
            samples.append(dict(id=name, instrument='celesta', pitch=pitch, file=f'{name}.wav'))
        manifest = dict(version=1, name=destination.name, title='The Fire March',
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
    parser.add_argument('--out', type=Path, default=ROOT / 'music/out/the_fire_march')
    parser.add_argument('--preview-volume', type=float, default=.75)
    parser.add_argument('--no-preview', action='store_true')
    args = parser.parse_args()
    if not args.soundfont.is_file():
        parser.error('soundfont missing')
    build(args.out.resolve(), args.soundfont.resolve(), not args.no_preview, args.preview_volume)
