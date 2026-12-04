#!/usr/bin/env python3
"""Arrange Tchaikovsky Sugar Plum Fairy for deep piano and glockenspiel."""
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
import xml.etree.ElementTree as ET
from scipy import signal

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tools import music_build as renderer
from lightsd.music.bundle import load_bundle
from lightsd.sdk import SDK
from lightsd.validate import static_check

BPM = 72
BEAT = 60 / BPM
PROGRAMS = {'piano': 0, 'glockenspiel': 9}
PANS = {'piano': 52, 'glockenspiel': 82}
SCORE = ROOT / 'music/scores/tchaikovsky_sugar_plum_fairy.mxl'
SOURCE_URL = 'https://github.com/musetrainer/library/blob/master/scores/Dance_of_the_sugar_plum_fairy.mxl'


def source_notes():
    with zipfile.ZipFile(SCORE) as archive:
        container=ET.fromstring(archive.read('META-INF/container.xml'))
        rootfile=next(e for e in container.iter() if e.tag.endswith('rootfile'))
        root=ET.fromstring(archive.read(rootfile.attrib['full-path']))
    notes, ties, base, divisions = [], {}, 0.0, 1
    for measure in root.find('part').findall('measure'):
        value=measure.findtext('attributes/divisions')
        if value is not None: divisions=int(value)
        cursor,last_start,end=0.0,0.0,0.0
        if measure.find('.//repeat') is not None:
            raise ValueError('source repeats require explicit expansion')
        for event in measure:
            if event.tag in ('backup','forward'):
                cursor+=(-1 if event.tag=='backup' else 1)*int(event.findtext('duration'))/divisions
            elif event.tag=='note':
                if event.find('grace') is not None: continue
                duration=int(event.findtext('duration'))/divisions
                start=last_start if event.find('chord') is not None else cursor
                if event.find('chord') is None:
                    last_start=start
                    cursor+=duration
                end=max(end,start+duration)
                pitch=event.find('pitch')
                if pitch is None: continue
                midi=(int(pitch.findtext('octave'))+1)*12+{'C':0,'D':2,'E':4,'F':5,'G':7,'A':9,'B':11}[pitch.findtext('step')]+int(pitch.findtext('alter','0'))
                staff=int(event.findtext('staff','1'))
                key=(staff,event.findtext('voice','1'),midi)
                kinds={t.attrib['type'] for t in event.findall('tie')}
                if 'stop' in kinds:
                    note=ties.pop(key)
                    note['length']=base+start+duration-note['beat']
                else:
                    note=dict(beat=base+start,length=duration,pitch=midi,staff=staff,
                              staccato=event.find('.//staccato') is not None)
                    notes.append(note)
                if 'start' in kinds: ties[key]=note
        if abs(end-2)>1e-8: raise ValueError('unexpected source measure length')
        base+=end
    if ties: raise ValueError('unterminated source ties')
    return sorted(notes,key=lambda n:(n['beat'],n['staff'],n['pitch'])),base


def compose():
    source,end=source_notes()
    assert end==106
    notes=[]
    for n in source:
        beat,length,pitch=n['beat'],n['length'],n['pitch']
        piano_pitch=pitch-12 if n['staff']==1 else pitch
        velocity=57 if n['staff']==2 and pitch<53 else 48
        velocity+=int(4*np.sin(np.pi*(beat%8)/8))
        gate=.6 if n['staccato'] else .9
        notes.append(renderer.Note(beat*BEAT,length*BEAT*gate,piano_pitch,velocity,'piano'))
        if n['staff']==2 and pitch<=48 and beat==int(beat) and pitch-12>=21:
            notes.append(renderer.Note(beat*BEAT,length*BEAT*.95,pitch-12,42,'piano'))
    top={}
    for n in source:
        if n['staff']==1 and n['pitch']>=80:
            if n['beat'] not in top or n['pitch']>top[n['beat']]['pitch']: top[n['beat']]=n
    for beat,n in top.items():
        notes.append(renderer.Note(beat*BEAT,max(.15,n['length']*BEAT*.85),n['pitch']-12,58,'glockenspiel'))
    # Merge piano unisons so one staff's note-off cannot silence another's sustain.
    merged=[]
    for inst in PROGRAMS:
        for pitch in sorted({n.pitch for n in notes if n.instrument==inst}):
            voice=sorted((n for n in notes if n.instrument==inst and n.pitch==pitch),key=lambda n:n.t)
            for note in voice:
                if merged and merged[-1].instrument==inst and merged[-1].pitch==pitch and note.t<merged[-1].t+merged[-1].dur-1e-8:
                    prev=merged[-1];prev.dur=max(prev.t+prev.dur,note.t+note.dur)-prev.t
                    prev.velocity=max(prev.velocity,note.velocity)
                else: merged.append(note)
    duration=round((end*BEAT+6)*renderer.RATE)
    blocks=[(0,8,'The dark curtain'),(8,40,'Dance of the fairy rings'),(40,64,'Woven fairy ribbons'),
            (64,80,'The crystal palace'),(80,100,'The grand fairy company'),(100,113.2,'The final star')]
    sections=[dict(start=round(a*BEAT*renderer.RATE),end=round(b*BEAT*renderer.RATE),
                   name=title,bpm=BPM,instrument='glockenspiel',pitches=[76,79,83]) for a,b,title in blocks]
    sections[-1]['end']=duration
    return sorted(merged,key=lambda n:(n.t,n.instrument,n.pitch)),sections,duration


def resonant_room(audio):
    low=signal.sosfilt(signal.butter(2,190,fs=renderer.RATE,output='sos'),audio,axis=0)
    audio+=low.astype(np.float32)*.35
    rng=np.random.default_rng(71)
    t=np.arange(round(1.8*renderer.RATE))/renderer.RATE
    ir=rng.normal(size=(len(t),2))*np.exp(-t[:,None]/.48)
    ir=signal.sosfilt(signal.butter(2,3200,fs=renderer.RATE,output='sos'),ir,axis=0)
    ir/=np.sqrt(np.sum(ir*ir,axis=0))
    for channel in range(2):
        audio[:,channel]+=signal.fftconvolve(audio[:,channel],ir[:,channel])[:len(audio)]*.19
    return audio

def build(destination, soundfont, make_preview=True, volume=1.0):
    if destination.exists():
        raise ValueError('output exists; choose a new bundle name')
    animation = ROOT / 'animations/sugar_plum_fairy.py'
    code = animation.read_text()
    report = static_check(code)
    if not report.ok:
        raise ValueError('; '.join(report.errors))
    if report.meta['name'] != destination.name:
        raise ValueError('animation and bundle names must match')
    spec = importlib.util.spec_from_file_location('fairy_visual', animation)
    visual = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(visual)
    notes, sections, duration = compose()
    if abs(visual.MUSICAL_CONTEXT['duration'] - duration / renderer.RATE) > 1 / renderer.RATE:
        raise ValueError('visual and musical timelines differ in length')
    destination.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=destination.parent, prefix='.sugar-plum-') as tmp:
        stage = Path(tmp) / 'bundle'
        stage.mkdir()
        audio = renderer.synthesize(notes, duration, stage, soundfont, 'backdrop', programs=PROGRAMS, pans=PANS)
        audio = resonant_room(audio)
        centers, gains = [], []
        for section in sections:
            part = audio[section['start']:section['end']]
            rms = float(np.sqrt(np.mean(part * part)))
            centers.append((section['start'] + section['end']) / 2)
            gains.append(np.clip(.070 / max(rms, 1e-6), .5, 32))
        audio *= np.interp(np.arange(duration), centers, gains)[:, None]
        audio *= min(1, .50 / max(float(np.max(np.abs(audio))), 1e-9))
        fade = np.minimum(1, np.minimum(np.arange(duration) / renderer.RATE,
                                       (duration - 1 - np.arange(duration)) / (6 * renderer.RATE)))
        audio *= fade[:, None]
        renderer.save_wav(stage / 'backdrop.wav', audio)
        sdk = SDK(100)
        frames = np.empty((int(np.ceil(duration * renderer.FPS / renderer.RATE)), 100, 3), np.uint8)
        for i in range(len(frames)):
            frames[i] = visual.render(i / renderer.FPS, 1 / renderer.FPS, 100, sdk, visual.PARAMS)
        np.save(stage / 'lights.npy', frames)
        samples = []
        for pitch in (76, 79, 83):
            name = f'glockenspiel_{pitch}'
            sample = renderer.synthesize([renderer.Note(0, .35, pitch, 48, 'glockenspiel')],
                                         renderer.RATE * 4, stage, soundfont, name,
                                         programs=PROGRAMS, pans=PANS)
            sample *= min(16, .4 / max(float(np.max(np.abs(sample))), 1e-9))
            sample[-renderer.RATE // 4:] *= np.linspace(1, 0, renderer.RATE // 4)[:, None]
            renderer.save_wav(stage / f'{name}.wav', sample)
            samples.append(dict(id=name, instrument='glockenspiel', pitch=pitch, file=f'{name}.wav'))
        manifest = dict(version=1, name=destination.name, title='Dance of the Sugar Plum Fairy',
                        sample_rate=renderer.RATE, fps=renderer.FPS, num_leds=100,
                        duration_samples=duration, audio='backdrop.wav', lights='lights.npy',
                        sections=sections, samples=samples, score='score.json', note_count=len(notes),
                        visual_score=dict(independent=True, cues=visual.LIGHT_SCORE,
                                          musical_context=visual.MUSICAL_CONTEXT,
                                          source_sha256=hashlib.sha256(code.encode()).hexdigest()),
                        provenance=dict(original_composition=False, composer="Pyotr Ilyich Tchaikovsky",
                                        score_source=SOURCE_URL, score_license="Public Domain",
                                        score_sha256=hashlib.sha256(SCORE.read_bytes()).hexdigest(),
                                        programs=PROGRAMS, pans=PANS,
                                        soundfont_sha256=hashlib.sha256(soundfont.read_bytes()).hexdigest(),
                                        builder_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest()))
        (stage / 'manifest.json').write_text(json.dumps(manifest, indent=2) + '\n')
        (stage / 'score.json').write_text(json.dumps([vars(n) for n in notes], indent=2) + '\n')
        (stage / 'light_score.py').write_text(code)
        (stage / 'ATTRIBUTION.md').write_text((ROOT / 'music/scores/SUGAR_PLUM_ATTRIBUTION.md').read_text())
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
    parser.add_argument('--out', type=Path, default=ROOT / 'music/out/sugar_plum_fairy')
    parser.add_argument('--preview-volume', type=float, default=1.0)
    parser.add_argument('--no-preview', action='store_true')
    args = parser.parse_args()
    if not args.soundfont.is_file():
        parser.error('soundfont missing')
    build(args.out.resolve(), args.soundfont.resolve(), not args.no_preview, args.preview_volume)
