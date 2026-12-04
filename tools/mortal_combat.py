#!/usr/bin/env python3
"""Build an original deep techno-house arena track with metallic calls and dub chords."""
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

BPM = 126
BEAT = 60 / BPM
MUSICAL_BEATS = 352
PROGRAMS = {'bass': 38, 'dub': 89, 'blade': 81, 'metal': 11, 'drone': 91}
PANS = {'bass': 64, 'dub': 42, 'blade': 74, 'metal': 88, 'drone': 56}
CHORDS = [(36,48,51,55,58),(32,44,48,51,55),(34,46,50,53,60),(31,43,47,50,53)]
CALLS = [[(72,1.5),(67,.5),(70,.75),(75,.25),(72,1)],
         [(67,.75),(70,.25),(72,1),(75,.5),(74,.5),(72,1)],
         [(70,1),(65,.5),(67,.5),(74,1),(72,1)],
         [(71,1.5),(74,.5),(77,.5),(74,.5),(67,1)]]
BLOCKS = [('The bronze gates',16,'intro'),('Shadow footwork',48,'groove'),
          ('Red and jade',48,'duel'),('The pulse hall',32,'hall'),
          ('Held breath',32,'break'),('Charge the arena',48,'build'),
          ('The deep combat',96,'drop'),('One arena',32,'outro')]


def section_kind(beat):
    start=0
    for _,length,kind in BLOCKS:
        if start<=beat<start+length: return kind
        start+=length
    return 'tail'


def compose():
    notes,sections=[],[]
    def add(beat,length,pitch,velocity,instrument):
        notes.append(renderer.Note(beat*BEAT,length*BEAT,pitch,velocity,instrument))
    cursor=0
    for title,beats,kind in BLOCKS:
        sections.append(dict(start=round(cursor*BEAT*renderer.RATE),end=round((cursor+beats)*BEAT*renderer.RATE),
                             name=title,bpm=BPM,instrument='metal',pitches=[72,75,79]))
        for bar in range(beats//4):
            at=cursor+bar*4
            low,root,third,fifth,seventh=CHORDS[(bar//2)%4]
            if kind=='outro' and bar>=6: low,root,third,fifth,seventh=CHORDS[0]
            for k,offset in enumerate((0,.75,1.5,2,2.75,3.5)):
                pitch=low+(7 if k==4 and bar%2 else 0)
                add(at+offset,.29 if k%3 else .43,pitch,72 if kind!='break' else 46,'bass')
            if kind not in ('intro','break'):
                for off in (.65,2.25,3.5):
                    for pitch in (third+12,fifth+12,seventh+12):
                        add(at+off,.48,pitch,62,'dub')
            if kind in ('duel','drop') and bar%4<2:
                pos=at
                for pitch,length in CALLS[bar%4]:
                    add(pos,length*.82,pitch,70 if kind=='drop' else 60,'blade')
                    pos+=length
            if kind in ('duel','hall','drop') and bar%4>=2:
                for k,offset in enumerate((.5,1.75,3)):
                    add(at+offset,.6,(root+24,fifth+12,seventh+12)[k],57,'metal')
            if kind in ('intro','break','build'):
                add(at,3.7,root,43,'drone')
                if bar%2==0:
                    add(at+.5,1.2,fifth+24,43,'metal')
                    add(at+2.5,.8,third+24,40,'metal')
            if kind=='build':
                for k in range(8):
                    add(at+k*.5,.2,(root+12,fifth+12,seventh+12,third+12)[k%4],43+bar,'blade')
        cursor+=beats
    for pitch in (60,63,67): add(348,3.5,pitch,60,'dub')
    add(348,3.5,84,53,'metal')
    duration=round((cursor*BEAT+4)*renderer.RATE)
    sections[-1]['end']=duration
    return sorted(notes,key=lambda n:(n.t,n.instrument,n.pitch)),sections,duration


def voice(note):
    tail=.4 if note.instrument=='metal' else .16
    t=np.arange(max(1,round((note.dur+tail)*renderer.RATE)))/renderer.RATE
    f=440*2**((note.pitch-69)/12)
    attack=np.minimum(1,t/(.015 if note.instrument=='dub' else .004))
    release=np.minimum(1,np.maximum(0,(note.dur+tail-t)/tail))
    if note.instrument=='bass':
        wave=np.sin(2*np.pi*f*t)+.35*np.sin(2*np.pi*f*2*t)+.08*np.sin(2*np.pi*f*3*t)
        envelope=np.exp(-t*4.8)
    elif note.instrument=='metal':
        wave=np.sin(2*np.pi*f*t+2.4*np.sin(2*np.pi*f*1.414*t)*np.exp(-t*5))
        wave+=.18*np.sin(2*np.pi*f*2.73*t)*np.exp(-t*9)
        envelope=np.exp(-t*3.6)
    elif note.instrument=='dub':
        wave=sum(np.sin(2*np.pi*f*d*h*t)/(h*h*2) for d in (.997,1.003) for h in (1,2,3,4))
        envelope=np.exp(-t*4.5)
    elif note.instrument=='blade':
        phase=2*np.pi*f*t+.025*np.sin(2*np.pi*4.3*t)
        wave=sum(np.sin(phase*h)/(h**1.4) for h in range(1,7))*.5
        envelope=np.exp(-t*2.4)
    else:
        wave=np.sin(2*np.pi*f*t)+.25*np.sin(2*np.pi*f*1.002*t)+.13*np.sin(2*np.pi*f*3*t)
        envelope=np.minimum(1,t/.3)*np.exp(-t*.4)
    gain={'bass':.29,'dub':.14,'blade':.18,'metal':.12,'drone':.08}[note.instrument]*note.velocity/100
    return (wave*envelope*attack*release*gain).astype(np.float32)

def drum_layer(length):
    out=np.zeros((length,2),np.float32)
    rng=np.random.default_rng(126)
    t=np.arange(round(.34*renderer.RATE))/renderer.RATE
    kick=np.sin(2*np.pi*(40*t+95*.027*(1-np.exp(-t/.027))))
    kick*=np.exp(-t*11.5)*np.minimum(1,t/.0015)*.34
    t=np.arange(round(.15*renderer.RATE))/renderer.RATE
    noise=rng.normal(size=len(t)); noise-=np.roll(noise,1)*.75
    clap=noise*np.exp(-t*32)*np.minimum(1,t/.001)*.047
    t=np.arange(round(.08*renderer.RATE))/renderer.RATE
    noise=rng.normal(size=len(t)); noise-=np.roll(noise,1)
    hat=noise*np.exp(-t*75)*np.minimum(1,t/.001)*.014
    t=np.arange(round(.19*renderer.RATE))/renderer.RATE
    tom=np.sin(2*np.pi*(74*t+55*.035*(1-np.exp(-t/.035))))*np.exp(-t*19)*np.minimum(1,t/.002)*.15
    def add(start, sample, gain, pan=0):
        start=round(start*BEAT*renderer.RATE); end=min(length,start+len(sample))
        if end<=start: return
        out[start:end,0]+=sample[:end-start]*gain*(1-pan*.25)
        out[start:end,1]+=sample[:end-start]*gain*(1+pan*.25)
    for beat in range(MUSICAL_BEATS):
        kind=section_kind(beat)
        strength=.28 if kind=='break' else (.65 if kind=='intro' else 1)
        add(beat,kick,strength)
        if beat%4 in (1,3): add(beat,clap,.6 if kind in ('intro','break') else 1)
        add(beat+.56,hat,1 if kind!='break' else .4,(-1 if beat%2 else 1))
        if kind in ('duel','drop'): add(beat+.25,hat,.32,-1)
        if 216<=beat<224:
            for step in range(4): add(beat+step*.25,clap,.25+(beat-216)*.055)
        if beat%16==15 and kind in ('duel','hall','drop'):
            add(beat+.25,tom,.8,-1)
            add(beat+.75,tom,.65,1)
        if beat%32==31 and kind not in ('break','outro'):
            add(beat+.75,clap,.45)
    return out


def synthesize(notes,length,sample=False):
    tonal=np.zeros((length,2),np.float32)
    send=np.zeros_like(tonal)
    for note in notes:
        wave=voice(note); start=round(note.t*renderer.RATE); end=min(length,start+len(wave))
        if end<=start: continue
        pan=(PANS[note.instrument]-64)/64
        for channel,gain in enumerate((1-pan*.3,1+pan*.3)):
            tonal[start:end,channel]+=wave[:end-start]*gain
            if note.instrument in ('dub','metal'): send[start:end,channel]+=wave[:end-start]*gain
    if sample: return tonal
    for beats,gain in ((.75,.30),(1.5,.13)):
        delay=round(BEAT*beats*renderer.RATE)
        tonal[delay:]+=send[:-delay,::-1]*gain
    phase=(np.arange(length)/renderer.RATE)%BEAT
    tonal*=(.32+.68*(1-np.exp(-phase/.065)))[:,None]
    return np.tanh((tonal+drum_layer(length))*1.15).astype(np.float32)

def build(destination, make_preview=True, volume=.20):
    if destination.exists():
        raise ValueError('output exists; choose a new bundle name')
    animation = ROOT / 'animations/mortal_combat_deep_house.py'
    code = animation.read_text()
    report = static_check(code)
    if not report.ok:
        raise ValueError('; '.join(report.errors))
    if report.meta['name'] != destination.name:
        raise ValueError('animation and bundle names must match')
    spec = importlib.util.spec_from_file_location('arena_visual', animation)
    visual = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(visual)
    notes, sections, duration = compose()
    if abs(visual.MUSICAL_CONTEXT['duration'] - duration / renderer.RATE) > 1 / renderer.RATE:
        raise ValueError('visual and musical timelines differ in length')
    destination.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=destination.parent, prefix='.mortal-combat-') as tmp:
        stage = Path(tmp) / 'bundle'
        stage.mkdir()
        renderer.write_midi(notes, stage / 'backdrop.mid', programs=PROGRAMS, pans=PANS)
        audio = synthesize(notes, duration)
        audio *= .54 / max(float(np.max(np.abs(audio))), 1e-9)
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
        for pitch in (72, 75, 79):
            name = f'metal_{pitch}'
            sample = synthesize([renderer.Note(0, .35, pitch, 64, 'metal')], renderer.RATE * 4, sample=True)
            sample *= min(16, .4 / max(float(np.max(np.abs(sample))), 1e-9))
            sample[-renderer.RATE // 4:] *= np.linspace(1, 0, renderer.RATE // 4)[:, None]
            renderer.save_wav(stage / f'{name}.wav', sample)
            samples.append(dict(id=name, instrument='metal', pitch=pitch, file=f'{name}.wav'))
        manifest = dict(version=1, name=destination.name, title='Mortal Combat Deep House',
                        sample_rate=renderer.RATE, fps=renderer.FPS, num_leds=100,
                        duration_samples=duration, audio='backdrop.wav', lights='lights.npy',
                        sections=sections, samples=samples, score='score.json', note_count=len(notes),
                        visual_score=dict(independent=True, cues=visual.LIGHT_SCORE,
                                          musical_context=visual.MUSICAL_CONTEXT,
                                          source_sha256=hashlib.sha256(code.encode()).hexdigest()),
                        provenance=dict(original_composition=True, programs=PROGRAMS, pans=PANS,
                                        synthesis="sub bass, dub chords, metallic FM calls, DSP drums and toms, stereo echo, sidechain",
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
    parser.add_argument('--out', type=Path, default=ROOT / 'music/out/mortal_combat_deep_house')
    parser.add_argument('--preview-volume', type=float, default=.20)
    parser.add_argument('--no-preview', action='store_true')
    args = parser.parse_args()
    build(args.out.resolve(), not args.no_preview, args.preview_volume)
