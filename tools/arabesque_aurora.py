#!/usr/bin/env python3
"""Build Debussy's complete First Arabesque as a midnight aurora for concert piano."""
from __future__ import annotations

import argparse
from collections import defaultdict, deque
import hashlib
import importlib.util
import json
from pathlib import Path
import sys
import tempfile
import zipfile

import mido
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tools import music_build as renderer
from lightsd.music.bundle import load_bundle
from lightsd.sdk import SDK
from lightsd.validate import static_check

SCORE = ROOT / 'music/scores/arabesque/score.mid'
ANIMATION = ROOT / 'animations/arabesque_midnight_aurora.py'
PROGRAMS = {'piano': 0}
PANS = {'piano': 64}
TEMPO = [(0,112),(16,112),(20,102),(24,112),(48,116),(60,122),(64,106),
         (68,112),(84,112),(88,100),(92,112),(96,100),(100,110),(136,114),
         (144,108),(152,96),(180,96),(184,108),(192,112),(200,96),
         (204,108),(212,112),(216,96),(244,96),(248,104),(256,108),
         (264,100),(276,90),(280,112),(296,104),(300,112),(328,118),
         (340,122),(344,110),(352,112),(364,100),(374,92),(386,88),
         (390,108),(406,108),(414,96),(418,84),(422,80),(423,80)]
PASSAGES = [(0,'First stars'),(8,'The aurora unfurls'),(64,'The silver crossing'),
            (100,'Crystal terraces'),(152,'Suspended jewels'),(184,'The meteor cascade'),
            (216,'The nocturne garden'),(248,'Celestial doors'),(280,'The aurora returns'),
            (344,'The luminous canopy'),(374,'The sky holds still'),
            (390,'Ascending starlace'),(418,'The last constellation')]


def beat_seconds(beat):
    beat = float(beat)
    total = 0.0
    for (a, bpm_a), (b, bpm_b) in zip(TEMPO, TEMPO[1:]):
        u = max(0.0, min(float(beat), b) - a)
        sa, sb = 60 / bpm_a, 60 / bpm_b
        total += u * sa + .5 * (sb - sa) * u * u / (b - a)
        if beat <= b:
            return total
    return total + max(0, beat - 423) * 60 / 80


def source_notes():
    midi = mido.MidiFile(SCORE)
    notes = []
    end = 0
    for hand, track in zip(('upper','lower'), midi.tracks[1:]):
        tick = 0
        active = defaultdict(deque)
        for event in track:
            tick += event.time
            beat = tick / midi.ticks_per_beat
            if event.type == 'note_on' and event.velocity:
                active[(event.channel,event.note)].append(beat)
            elif event.type == 'note_off' or (event.type == 'note_on' and not event.velocity):
                onset = active[(event.channel,event.note)].popleft()
                notes.append((onset,beat-onset,event.note,hand))
        if any(active.values()):
            raise ValueError('unterminated source notes')
        end = max(end,tick/midi.ticks_per_beat)
    return sorted(notes), end


def dynamic_lift(beat):
    points = [(0,0),(48,2),(60,10),(64,-2),(100,-2),(136,5),(144,8),(152,-4),
              (180,-3),(192,8),(200,-3),(212,9),(216,-4),(244,-3),(248,12),
              (260,10),(276,-8),(280,0),(320,2),(340,11),(344,0),(374,-7),
              (390,-6),(406,-7),(418,-13),(423,-15)]
    return float(np.interp(beat, [p[0] for p in points], [p[1] for p in points]))


def compose():
    source, end = source_notes()
    # Deduplicate shared-staff unisons at the same onset; rearticulations survive.
    grouped = {}
    for beat,length,pitch,hand in source:
        grouped[(beat,pitch)] = max(length, grouped.get((beat,pitch),0))
    notes = []
    for pitch in sorted({p for b,p in grouped}):
        voice = sorted((b,l) for (b,p),l in grouped.items() if p == pitch)
        for i,(beat,length) in enumerate(voice):
            stop = min(beat+length, voice[i+1][0]) if i+1 < len(voice) else beat+length
            onset = beat_seconds(beat)
            # Rich bass without overpowering the clear, cantabile upper voice.
            register = 4 if pitch >= 72 else (-7 if pitch < 48 else 0)
            phrase = 2.5 * np.sin(np.pi * (beat % 8) / 8)
            velocity = int(np.clip(48 + register + phrase + dynamic_lift(beat),27,68))
            notes.append(renderer.Note(onset,max(.015,beat_seconds(stop)-onset),pitch,velocity,'piano'))
    duration = round((beat_seconds(end)+7)*renderer.RATE)
    sections = []
    for i,(beat,title) in enumerate(PASSAGES):
        stop = round(beat_seconds(PASSAGES[i+1][0])*renderer.RATE) if i+1<len(PASSAGES) else duration
        bpm = 60/(beat_seconds(beat+1)-beat_seconds(beat))
        sections.append(dict(start=round(beat_seconds(beat)*renderer.RATE),end=stop,
                             name=title,bpm=bpm,instrument='piano',pitches=[76,80,83]))
    return sorted(notes,key=lambda n:(n.t,n.pitch)),sections,duration


def choreography_cues():
    source,_ = source_notes()
    attacks = sorted({round(b,9) for b,l,p,h in source})
    upper = defaultdict(list)
    harmony = defaultdict(list)
    for beat,length,pitch,hand in source:
        harmony[round(beat,9)].append(pitch)
        if hand == 'upper' and length >= .70 and pitch >= 60:
            upper[round(beat,9)].append((pitch,length))
    melody = [(b,round(max(l for p,l in group),6)) for b,group in sorted(upper.items())]
    chords = []
    for b,pitches in sorted(harmony.items()):
        if len({p%12 for p in pitches})>=3 and (not chords or b-chords[-1]>=4):
            chords.append(b)
    return attacks,melody,chords


def write_cues():
    attacks,melody,chords = choreography_cues()
    _,_,duration = compose()
    values = dict(BEAT_TIMES=tuple(round(beat_seconds(b),9) for b in np.arange(0,424,.25)),
                  ATTACKS=tuple(attacks),MELODY=tuple(melody),CHORDS=tuple(chords),
                  DURATION=duration/renderer.RATE)
    lines=ANIMATION.read_text().splitlines()
    for i,line in enumerate(lines):
        for key,value in values.items():
            if line.startswith(key+' = '):lines[i]=key+' = '+repr(value)
    ANIMATION.write_text('\n'.join(lines)+'\n')


def build(destination,soundfont,make_preview=True,volume=.90):
    if destination.exists():raise ValueError('output exists; choose a new bundle name')
    code=ANIMATION.read_text()
    report=static_check(code)
    if not report.ok:raise ValueError('; '.join(report.errors))
    if report.meta['name']!=destination.name:raise ValueError('animation/bundle name mismatch')
    spec=importlib.util.spec_from_file_location('arabesque_visual',ANIMATION)
    visual=importlib.util.module_from_spec(spec);spec.loader.exec_module(visual)
    notes,sections,duration=compose()
    if abs(visual.DURATION-duration/renderer.RATE)>1/renderer.RATE:raise ValueError('write visual cues first')
    destination.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=destination.parent,prefix='.arabesque-') as tmp:
        stage=Path(tmp)/'bundle';stage.mkdir()
        audio=renderer.synthesize(notes,duration,stage,soundfont,'backdrop',programs=PROGRAMS,pans=PANS)
        # Uniform headroom: retain written phrase dynamics and the final pianissimo.
        audio*=.34/max(float(np.max(np.abs(audio))),1e-9)
        audio[-renderer.RATE*4:]*=np.linspace(1,0,renderer.RATE*4)[:,None]
        renderer.save_wav(stage/'backdrop.wav',audio)
        sdk=SDK(100)
        frames=np.empty((int(np.ceil(duration*renderer.FPS/renderer.RATE)),100,3),np.uint8)
        for i in range(len(frames)):
            frames[i]=visual.render(i/renderer.FPS,1/renderer.FPS,100,sdk,visual.PARAMS)
        np.save(stage/'lights.npy',frames)
        samples=[]
        for pitch in (76,80,83):
            name=f'piano_{pitch}'
            sample=renderer.synthesize([renderer.Note(0,.32,pitch,47,'piano')],renderer.RATE*4,
                                      stage,soundfont,name,programs=PROGRAMS,pans=PANS)
            sample*=min(16,.35/max(float(np.max(np.abs(sample))),1e-9))
            sample[-renderer.RATE//4:]*=np.linspace(1,0,renderer.RATE//4)[:,None]
            renderer.save_wav(stage/f'{name}.wav',sample)
            samples.append(dict(id=name,instrument='piano',pitch=pitch,file=f'{name}.wav'))
        manifest=dict(version=1,name=destination.name,title='First Arabesque — Midnight Aurora',
                      sample_rate=renderer.RATE,fps=renderer.FPS,num_leds=100,duration_samples=duration,
                      audio='backdrop.wav',lights='lights.npy',sections=sections,samples=samples,
                      score='score.json',note_count=len(notes),
                      visual_score=dict(independent=True,cues=visual.LIGHT_SCORE,
                                        musical_context=visual.MUSICAL_CONTEXT,
                                        source_sha256=hashlib.sha256(code.encode()).hexdigest()),
                      provenance=dict(original_composition=False,composer='Claude Debussy',
                                      score_source='https://www.mutopiaproject.org/cgibin/piece-info.cgi?id=1777',
                                      score_license='Public Domain',typesetter='Keith OHara',
                                      source_note_count=len(source_notes()[0]),programs=PROGRAMS,pans=PANS,
                                      tempo_points=TEMPO,score_sha256=hashlib.sha256(SCORE.read_bytes()).hexdigest(),
                                      soundfont_sha256=hashlib.sha256(soundfont.read_bytes()).hexdigest(),
                                      builder_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest()))
        (stage/'manifest.json').write_text(json.dumps(manifest,indent=2)+'\n')
        (stage/'score.json').write_text(json.dumps([vars(n) for n in notes],indent=2)+'\n')
        (stage/'light_score.py').write_text(code)
        (stage/'ATTRIBUTION.md').write_text((SCORE.parent/'ATTRIBUTION.md').read_text())
        load_bundle(stage);stage.rename(destination)
    bundle=load_bundle(destination)
    archive=destination.with_suffix('.zip')
    with zipfile.ZipFile(archive,'w',zipfile.ZIP_DEFLATED) as out:
        for path in sorted(destination.iterdir()):out.write(path,path.name)
    levels=dict(duration_s=duration/renderer.RATE,note_count=len(notes),peak=float(np.max(np.abs(bundle.audio))),
                rms=float(np.sqrt(np.mean(bundle.audio**2))),archive_bytes=archive.stat().st_size,
                sections=[dict(name=s['name'],rms=float(np.sqrt(np.mean(bundle.audio[s['start']:s['end']]**2)))) for s in sections])
    (destination.parent/f'{destination.name}_levels.json').write_text(json.dumps(levels,indent=2)+'\n')
    print(json.dumps(levels,indent=2),flush=True)
    if make_preview:print(renderer.preview(bundle,destination.parent,stimuli=[],volume=volume),flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--soundfont',type=Path)
    parser.add_argument('--out',type=Path,default=ROOT/'music/out/arabesque_midnight_aurora')
    parser.add_argument('--preview-volume',type=float,default=.90)
    parser.add_argument('--no-preview',action='store_true')
    parser.add_argument('--write-cues',action='store_true')
    args=parser.parse_args()
    if args.write_cues:write_cues()
    else:
        if args.soundfont is None or not args.soundfont.is_file():parser.error('explicit soundfont path required')
        build(args.out.resolve(),args.soundfont.resolve(),not args.no_preview,args.preview_volume)
