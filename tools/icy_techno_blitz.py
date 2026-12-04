#!/usr/bin/env python3
"""Build an original psychedelic ice-techno house track with offline DSP synthesis."""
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

BPM = 132
BEAT = 60 / BPM
MUSICAL_BEATS = 384
PROGRAMS = {'bass': 38, 'acid': 81, 'chords': 90, 'lead': 81, 'ice': 8}
PANS = {'bass': 64, 'acid': 42, 'chords': 82, 'lead': 68, 'ice': 95}
CHORDS = [(42,54,57,61),(38,54,57,62),(33,52,57,61),(40,52,56,59)]
HOOK = [[(78,.75),(81,.25),(85,.5),(83,.5),(81,1),(78,.5),(76,.5)],
        [(78,.5),(85,.5),(88,.75),(85,.25),(83,1),(81,1)],
        [(81,.75),(85,.25),(88,.5),(85,.5),(83,.5),(81,.5),(76,1)],
        [(80,.5),(83,.5),(87,1),(85,.5),(83,.5),(80,1)]]
BLOCKS = [('Cryogenic gate',16,'intro'),('Subzero floor',48,'groove'),
          ('Prism engine',64,'prism'),('Acid on ice',48,'acid'),
          ('Frozen suspension',32,'break'),('Pressure rising',48,'build'),
          ('THE BLITZ',96,'drop'),('Neon afterimage',32,'outro')]


def section_kind(beat):
    start=0
    for _, length, kind in BLOCKS:
        if start <= beat < start+length: return kind
        start+=length
    return 'tail'


def compose():
    notes, sections = [], []
    def add(beat,length,pitch,velocity,instrument):
        notes.append(renderer.Note(beat*BEAT,length*BEAT,pitch,velocity,instrument))
    cursor=0
    for title,beats,kind in BLOCKS:
        sections.append(dict(start=round(cursor*BEAT*renderer.RATE),
                             end=round((cursor+beats)*BEAT*renderer.RATE),name=title,
                             bpm=BPM,instrument='ice',pitches=[78,81,85]))
        for bar in range(beats//4):
            at=cursor+bar*4
            low,root,third,fifth=CHORDS[(bar//2)%4]
            if kind=='outro' and bar>=6: low,root,third,fifth=CHORDS[0]
            for k in range(4):
                add(at+k+.5,.34,low,78 if kind!='break' else 48,'bass')
            if kind not in ('intro','break'):
                for off in (.5,1.75,2.5,3.5):
                    for pitch in (root+12,third+12,fifth+12):
                        add(at+off,.23,pitch,62 if kind!='build' else 53,'chords')
            density=16 if kind in ('acid','build','drop') else 8
            if kind=='break': density=4
            for k in range(density):
                pitch=(root,root+12,fifth,third+12,root+24,third,fifth+12,root+12)[(k+bar)%8]
                add(at+k*4/density,.15 if density==16 else .23,pitch,65 if kind=='acid' else 53,'acid')
            if kind in ('prism','drop') or (kind=='outro' and bar<6):
                pos=at
                for pitch,length in HOOK[bar%4]:
                    add(pos,length*.82,pitch,76 if kind=='drop' else 66,'lead')
                    pos+=length
            if kind in ('intro','break','build') or bar%4==3:
                for k,pitch in enumerate((root+24,fifth+24,third+24,fifth+24)):
                    add(at+k,.7,pitch,61 if kind=='break' else 54,'ice')
        cursor+=beats
    for pitch in (66,69,73): add(380,3.5,pitch,68,'chords')
    add(380,3.7,90,64,'ice')
    duration=round((cursor*BEAT+4)*renderer.RATE)
    sections[-1]['end']=duration
    return sorted(notes,key=lambda n:(n.t,n.instrument,n.pitch)),sections,duration


def voice(note):
    length=max(1,round((note.dur+.15)*renderer.RATE))
    t=np.arange(length)/renderer.RATE
    f=440*2**((note.pitch-69)/12)
    inst=note.instrument
    release=np.minimum(1,np.maximum(0,(note.dur+.15-t)/.15))
    attack=np.minimum(1,t/(.012 if inst=='chords' else .004))
    if inst=='ice':
        wave=np.sin(2*np.pi*f*t+1.8*np.sin(2*np.pi*f*2*t)*np.exp(-t*12))
        envelope=np.exp(-t*5)*attack*release
    elif inst=='bass':
        wave=np.sin(2*np.pi*f*t)+.28*np.sin(2*np.pi*f*2*t)
        envelope=np.exp(-t*6)*attack*release
    elif inst=='acid':
        cutoff=2+8*(.5+.5*np.sin(note.t*.47))
        wave=np.zeros_like(t)
        for h in range(1,13):
            wave+=np.sin(2*np.pi*f*h*t)/h*np.exp(-h/(1+cutoff*np.exp(-t*15)))
        envelope=np.exp(-t*12)*attack*release
    else:
        wave=np.zeros_like(t)
        for detune in (.996,1,1.004):
            for h in range(1,8): wave+=np.sin(2*np.pi*f*detune*h*t)/(h*4)
        envelope=np.exp(-t*(7 if inst=='chords' else 1.7))*attack*release
    gain={'bass':.25,'acid':.19,'chords':.12,'lead':.18,'ice':.13}[inst]*note.velocity/100
    return (wave*envelope*gain).astype(np.float32)


def drum_layer(length):
    out=np.zeros((length,2),np.float32)
    rng=np.random.default_rng(132)
    t=np.arange(round(.34*renderer.RATE))/renderer.RATE
    kick=np.sin(2*np.pi*(44*t+105*.024*(1-np.exp(-t/.024))))
    kick*=np.exp(-t*13)*np.minimum(1,t/.0015)*.36
    t=np.arange(round(.15*renderer.RATE))/renderer.RATE
    noise=rng.normal(size=len(t)); noise-=np.roll(noise,1)*.75
    clap=noise*np.exp(-t*32)*np.minimum(1,t/.001)*.065
    t=np.arange(round(.08*renderer.RATE))/renderer.RATE
    noise=rng.normal(size=len(t)); noise-=np.roll(noise,1)
    hat=noise*np.exp(-t*75)*np.minimum(1,t/.001)*.018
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
        add(beat+.54,hat,1 if kind!='break' else .4,(-1 if beat%2 else 1))
        if kind in ('acid','drop'): add(beat+.25,hat,.32,-1)
        if 248<=beat<256:
            for step in range(4): add(beat+step*.25,clap,.25+(beat-248)*.055)
        if beat%32==31 and kind not in ('break','outro'):
            add(beat+.75,clap,.45)
    return out


def synthesize(notes, length, sample=False):
    tonal=np.zeros((length,2),np.float32)
    for note in notes:
        wave=voice(note); start=round(note.t*renderer.RATE); end=min(length,start+len(wave))
        if end<=start: continue
        pan=(PANS[note.instrument]-64)/64
        tonal[start:end,0]+=wave[:end-start]*(1-pan*.3)
        tonal[start:end,1]+=wave[:end-start]*(1+pan*.3)
    if sample: return tonal
    delay=round(BEAT*.75*renderer.RATE)
    tonal[delay:,0]+=tonal[:-delay,1].copy()*.17
    # Sidechain the synth bus only: the kick stays crisp while the room pumps.
    phase=(np.arange(length)/renderer.RATE)%BEAT
    duck=.18+.82*(1-np.exp(-phase/.075))
    tonal*=duck[:,None]
    return np.tanh((tonal+drum_layer(length))*1.2).astype(np.float32)

def build(destination, make_preview=True, volume=.75):
    if destination.exists():
        raise ValueError('output exists; choose a new bundle name')
    animation = ROOT / 'animations/icy_techno_blitz.py'
    code = animation.read_text()
    report = static_check(code)
    if not report.ok:
        raise ValueError('; '.join(report.errors))
    if report.meta['name'] != destination.name:
        raise ValueError('animation and bundle names must match')
    spec = importlib.util.spec_from_file_location('icy_visual', animation)
    visual = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(visual)
    notes, sections, duration = compose()
    if abs(visual.MUSICAL_CONTEXT['duration'] - duration / renderer.RATE) > 1 / renderer.RATE:
        raise ValueError('visual and musical timelines differ in length')
    destination.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=destination.parent, prefix='.icy-techno-') as tmp:
        stage = Path(tmp) / 'bundle'
        stage.mkdir()
        renderer.write_midi(notes, stage / 'backdrop.mid', programs=PROGRAMS, pans=PANS)
        audio = synthesize(notes, duration)
        audio *= .62 / max(float(np.max(np.abs(audio))), 1e-9)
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
        for pitch in (78, 81, 85):
            name = f'ice_{pitch}'
            sample = synthesize([renderer.Note(0, .35, pitch, 64, 'ice')], renderer.RATE * 4, sample=True)
            sample *= min(16, .4 / max(float(np.max(np.abs(sample))), 1e-9))
            sample[-renderer.RATE // 4:] *= np.linspace(1, 0, renderer.RATE // 4)[:, None]
            renderer.save_wav(stage / f'{name}.wav', sample)
            samples.append(dict(id=name, instrument='ice', pitch=pitch, file=f'{name}.wav'))
        manifest = dict(version=1, name=destination.name, title='Icy Techno Blitz',
                        sample_rate=renderer.RATE, fps=renderer.FPS, num_leds=100,
                        duration_samples=duration, audio='backdrop.wav', lights='lights.npy',
                        sections=sections, samples=samples, score='score.json', note_count=len(notes),
                        visual_score=dict(independent=True, cues=visual.LIGHT_SCORE,
                                          musical_context=visual.MUSICAL_CONTEXT,
                                          source_sha256=hashlib.sha256(code.encode()).hexdigest()),
                        provenance=dict(original_composition=True, programs=PROGRAMS, pans=PANS,
                                        synthesis="additive detuned synths, FM ice bells, acid envelope, DSP drums, sidechain",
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
    parser.add_argument('--out', type=Path, default=ROOT / 'music/out/icy_techno_blitz')
    parser.add_argument('--preview-volume', type=float, default=.75)
    parser.add_argument('--no-preview', action='store_true')
    args = parser.parse_args()
    build(args.out.resolve(), not args.no_preview, args.preview_volume)
