#!/usr/bin/env python3
"""Build a complete Trepak chamber-orchestral arrangement with authored percussion."""
from __future__ import annotations
import argparse
from collections import defaultdict
import hashlib
import importlib.util
import json
from pathlib import Path
import sys
import tempfile
import xml.etree.ElementTree as ET
import zipfile
import numpy as np
from scipy import signal
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from tools import music_build as r
from lightsd.music.bundle import load_bundle
from lightsd.sdk import SDK
from lightsd.validate import static_check

SCORE=ROOT/'music/scores/trepak/source.musicxml'
ANIMATION=ROOT/'animations/trepak_chromatic_fireworks.py'
INTRO=8
END=160
FINAL=159
TEMPO=[(0,138),(130,138),(152,168),(160,180)]
PROGRAMS=dict(violin=40,viola=41,cello=42,bass=43,pizzicato=45,flute=73,horn=60,trumpet=56,timpani=47)
PANS=dict(violin=36,viola=77,cello=86,bass=63,pizzicato=88,flute=49,horn=72,trumpet=55,timpani=62)
PASSAGES=[(0,'Ignition'),(8,'The dance strikes'),(24,'The first answer'),
          (40,'The dancers leap'),(56,'The high flame'),(72,'The moonlit turn'),
          (88,'The heavy tread'),(104,'Pressure in the glass'),(120,'The full company'),
          (130,'Stringendo'),(152,'Prestissimo'),(159,'The final explosion')]


def beat_seconds(beat):
    total=0.0
    for (a,pa),(b,pb) in zip(TEMPO,TEMPO[1:]):
        u=max(0,min(float(beat),b)-a)
        total+=u*60/pa+.5*(60/pb-60/pa)*u*u/(b-a)
        if beat<=b:return total
    return total+max(0,beat-TEMPO[-1][0])*60/TEMPO[-1][1]


def source_notes():
    root=ET.parse(SCORE).getroot()
    notes=[]; ties={}; base=0.; divisions=1
    dynamics={1:76,2:67}; accents={1:False,2:False}
    mapping={'pp':39,'p':49,'mp':57,'mf':66,'f':79,'ff':91,'fff':103}
    for measure in root.find('part').findall('measure'):
        if measure.find('.//repeat') is not None:raise ValueError('unexpanded repeat')
        value=measure.findtext('attributes/divisions')
        if value is not None:divisions=int(value)
        cursor=last=extent=0.; chord_staccato=False; chord_accent=False
        for event in measure:
            if event.tag in ('backup','forward'):
                cursor+=(-1 if event.tag=='backup' else 1)*int(event.findtext('duration'))/divisions
            elif event.tag=='direction':
                staff=int(event.findtext('staff','1'))
                for item in event.findall('.//dynamics/*'):
                    if item.tag in mapping:dynamics[staff]=mapping[item.tag]
                    elif item.tag in ('sf','sfz','sffz'):accents[staff]=True
            elif event.tag=='note':
                if event.find('grace') is not None:raise ValueError('unexpected source grace note')
                length=int(event.findtext('duration'))/divisions
                chord=event.find('chord') is not None
                at=last if chord else cursor
                if not chord:
                    last=at;cursor+=length
                    chord_staccato=event.find('.//staccato') is not None
                    staff=int(event.findtext('staff','1'))
                    chord_accent=accents[staff] or event.find('.//accent') is not None or event.find('.//strong-accent') is not None
                    accents[staff]=False
                extent=max(extent,at+length)
                pitch=event.find('pitch')
                if pitch is None:continue
                staff=int(event.findtext('staff','1'))
                midi=(int(pitch.findtext('octave'))+1)*12+{'C':0,'D':2,'E':4,'F':5,'G':7,'A':9,'B':11}[pitch.findtext('step')]+int(pitch.findtext('alter','0'))
                key=(staff,event.findtext('voice','1'),midi)
                kinds={tie.attrib['type'] for tie in event.findall('tie')}
                if 'stop' in kinds:
                    if key not in ties:raise ValueError('orphan source tie')
                    note=ties.pop(key);note['length']=base+at+length-note['beat']
                else:
                    note=dict(beat=base+at,length=length,pitch=midi,staff=staff,
                              velocity=dynamics[staff],staccato=chord_staccato,accent=chord_accent)
                    notes.append(note)
                if 'start' in kinds:ties[key]=note
        if abs(extent-2)>1e-8:raise ValueError('unexpected measure duration')
        base+=extent
    if ties:raise ValueError('unterminated source ties')
    if base!=152:raise ValueError('expected complete 76-bar Trepak')
    return sorted(notes,key=lambda n:(n['beat'],n['staff'],n['pitch'])),base


def percussion_events():
    events=[]
    def add(b,kind,strength):events.append(dict(beat=float(b),kind=kind,strength=float(strength)))
    for b,strength in ((0,.65),(2,.5),(3.5,.55),(4,.7),(5,.6),(6,.75),(6.5,.6),(7,.8),(7.5,.85)):
        add(b,'bass_drum',strength)
    for b in (4,5,6,6.5,7,7.25,7.5,7.75):add(b,'snare',.30+(b-4)*.11)
    for bar in range(76):
        b=INTRO+bar*2
        middle=32<=bar<48
        tension=48<=bar<56
        closing=bar>=64
        weight=.9 if closing else .7 if not middle else .34
        add(b,'bass_drum',weight)
        if not middle:
            for offset in (0,.5,1,1.5):
                if b+offset<FINAL:add(b+offset,'tambourine',.32 if offset%1 else .44)
            if closing or tension:
                add(b+1,'bass_drum',.6)
                add(b+.75,'snare',.28 if tension else .44)
                add(b+1.5,'snare',.4 if tension else .56)
        elif bar%4==0:
            add(b+1.5,'tambourine',.18)
        if bar in (0,8,16,24,56,64,68,72):add(b,'cymbal',.4 if bar<56 else .65)
    # No drum is scheduled after the final chord; the closure is one conclusive hit.
    events=[e for e in events if e['beat']<FINAL]
    for kind,weight in (('bass_drum',1),('snare',.88),('cymbal',1)):
        add(FINAL,kind,weight)
    return sorted(events,key=lambda e:(e['beat'],e['kind']))


def compose():
    source,end=source_notes();notes=[]
    top={}
    for n in source:
        if n['staff']==1:
            top[n['beat']]=max(top.get(n['beat'],0),n['pitch'])
    for n in source:
        b=n['beat']+INTRO;p=n['pitch']; middle=72<=b<104
        if n['staff']==1:
            voice='violin' if p>=72 else 'viola'
            if middle:voice='viola' if p>=65 else 'pizzicato'
        else:voice='bass' if p<48 else ('pizzicato' if middle else 'cello')
        velocity=min(106,max(42,n['velocity']*.76+12+(10 if n['accent'] else 0)))
        if b>=130:velocity=min(110,velocity+(b-130)*.3)
        duration=max(.025,beat_seconds(b+n['length'])-beat_seconds(b))
        gate=.58 if n['staccato'] else .88
        notes.append(r.Note(beat_seconds(b),duration*gate,p,round(velocity),voice))
        if n['staff']==1 and p==top[n['beat']] and not middle and int(n['beat']//2)%8<4:
            notes.append(r.Note(beat_seconds(b),duration*.78,p,round(velocity*.65),'flute'))
        if n['staff']==2 and p>=48 and p<65 and abs(b-round(b/2)*2)<1e-7 and not middle:
            notes.append(r.Note(beat_seconds(b),min(duration*.85,.34),p,round(velocity*.58),'horn'))
        if n['accent'] and n['staff']==1 and p==top[n['beat']] and b>=120:
            notes.append(r.Note(beat_seconds(b),duration*.73,p-12,round(velocity*.58),'trumpet'))
    # Pitched drum weight follows the dance's actual bass foundations.
    for e in percussion_events():
        if e['kind']=='bass_drum' and (e['beat']%4==0 or e['beat']==FINAL):
            b=e['beat'];p=43 if int(b//4)%2==0 or b==FINAL else 50
            notes.append(r.Note(beat_seconds(b),.45,p,round(56+24*e['strength']),'timpani'))
    # Consolidate exact unisons; otherwise one MIDI note-off can cut its doubling.
    unique={}
    for n in notes:
        key=(round(n.t,8),n.pitch,n.instrument)
        if key in unique:
            unique[key].dur=max(unique[key].dur,n.dur)
            unique[key].velocity=max(unique[key].velocity,n.velocity)
        else:unique[key]=n
    notes=sorted(unique.values(),key=lambda n:(n.t,n.instrument,n.pitch))
    duration=round((beat_seconds(END)+4.5)*r.RATE)
    sections=[]
    for i,(b,label) in enumerate(PASSAGES):
        stop=round(beat_seconds(PASSAGES[i+1][0])*r.RATE) if i+1<len(PASSAGES) else duration
        bpm=min(180,60/(beat_seconds(b+1)-beat_seconds(b)))
        sections.append(dict(start=round(beat_seconds(b)*r.RATE),end=stop,name=label,
                             bpm=bpm,instrument='timpani',pitches=[43,50]))
    return notes,sections,duration


def drum_voice(kind,rate,seed):
    rng=np.random.default_rng(seed)
    length={'bass_drum':.85,'snare':.36,'tambourine':.22,'cymbal':1.6}[kind]
    t=np.arange(round(length*rate))/rate
    noise=rng.normal(0,1,len(t))
    if kind=='bass_drum':
        phase=2*np.pi*(47*t+34*.045*(1-np.exp(-t/.045)))
        body=np.sin(phase)*np.exp(-t/ .20)+.23*np.sin(phase*1.57)*np.exp(-t/.11)
        skin=signal.sosfilt(signal.butter(2,900,fs=rate,output='sos'),noise)*np.exp(-t/.025)
        out=(body+.3*skin)*(1-np.exp(-t/.0018))
    elif kind=='snare':
        skin=signal.sosfilt(signal.butter(2,[500,9000],'bandpass',fs=rate,output='sos'),noise)
        out=(skin*.6+np.sin(2*np.pi*182*t)*.24)*np.exp(-t/.07)*(1-np.exp(-t/.001))
    elif kind=='tambourine':
        metal=sum(np.sin(2*np.pi*f*t+rng.uniform(0,6.28)) for f in (2801,3987,5521,7189))/4
        crisp=signal.sosfilt(signal.butter(2,4500,'highpass',fs=rate,output='sos'),noise)
        out=(metal*.35+crisp*.45)*np.exp(-t/.042)*(1-np.exp(-t/.0007))
    else:
        # Inharmonic bronze modes and a noise wash; no rising electronic sweep.
        metal=sum(np.sin(2*np.pi*f*t+rng.uniform(0,6.28)) for f in (831,1217,1807,2719,4051,6029))/6
        wash=signal.sosfilt(signal.butter(2,[1800,11000],'bandpass',fs=rate,output='sos'),noise)
        out=(wash*.58+metal*.32)*np.exp(-t/.40)*(1-np.exp(-t/.001))
    out=out.astype(np.float32)
    out*=1/max(float(np.max(np.abs(out))),1e-8)
    return out


def percussion_audio(duration):
    audio=np.zeros((duration,2),np.float32)
    levels=dict(bass_drum=.25,snare=.085,tambourine=.048,cymbal=.12)
    voices={kind:drum_voice(kind,r.RATE,921+i) for i,kind in enumerate(levels)}
    for e in percussion_events():
        at=round(beat_seconds(e['beat'])*r.RATE)
        wave=voices[e['kind']]*levels[e['kind']]*e['strength']
        count=min(len(wave),duration-at)
        pan=.42 if e['kind']=='tambourine' else .57 if e['kind']=='snare' else .5
        audio[at:at+count,0]+=wave[:count]*np.sqrt(1-pan)
        audio[at:at+count,1]+=wave[:count]*np.sqrt(pan)
    return audio


def write_cues():
    source,_=source_notes()
    groups=defaultdict(list)
    for n in source:
        if n['staff']==1:groups[n['beat']+INTRO].append(n['pitch'])
    melody=tuple((round(b,8),max(p)) for b,p in sorted(groups.items()))
    impacts=tuple((e['beat'],round(e['strength'],3)) for e in percussion_events() if e['kind']=='bass_drum')
    values=dict(BEAT_TIMES=tuple(round(beat_seconds(k/12),9) for k in range(END*12+1)),
                MELODY=melody,IMPACTS=impacts)
    text=ANIMATION.read_text()
    for key,value in values.items():
        start=text.index(key+' = ');end=text.index('\n',start)
        text=text[:start]+key+' = '+repr(value)+text[end:]
    ANIMATION.write_text(text)


def build(destination,soundfont,make_preview=True,volume=1):
    if destination.exists():raise ValueError('output exists; choose a fresh name')
    code=ANIMATION.read_text();report=static_check(code)
    if not report.ok:raise ValueError(report.errors)
    if report.meta['name']!=destination.name:raise ValueError('animation/bundle name mismatch')
    spec=importlib.util.spec_from_file_location('trepak_visual',ANIMATION)
    visual=importlib.util.module_from_spec(spec);spec.loader.exec_module(visual)
    notes,sections,duration=compose()
    if abs(visual.MUSICAL_CONTEXT['duration']-duration/r.RATE)>1/r.RATE:raise ValueError('timeline mismatch')
    destination.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=destination.parent,prefix='.trepak-') as tmp:
        stage=Path(tmp)/'bundle';stage.mkdir()
        audio=percussion_audio(duration)
        balances=dict(violin=1.12,viola=.80,cello=.85,bass=.80,pizzicato=.80,flute=.61,horn=.64,trumpet=.45,timpani=.70)
        orchestral=np.zeros_like(audio)
        for inst,program in PROGRAMS.items():
            print('Rendering',inst,flush=True)
            stem=r.synthesize([n for n in notes if n.instrument==inst],duration,stage,soundfont,inst,
                              programs={inst:program},pans=PANS)
            orchestral+=stem*balances[inst]
        orchestral*=.34/max(float(np.max(np.abs(orchestral))),1e-8)
        audio+=orchestral
        audio=signal.sosfilt(signal.butter(2,30,'highpass',fs=r.RATE,output='sos'),audio,axis=0).astype(np.float32)
        audio*=.58/max(float(np.max(np.abs(audio))),1e-8)
        audio[-r.RATE*2:]*=np.linspace(1,0,r.RATE*2)[:,None]
        r.save_wav(stage/'backdrop.wav',audio)
        sdk=SDK(100)
        frames=np.empty((int(np.ceil(duration*r.FPS/r.RATE)),100,3),np.uint8)
        for i in range(len(frames)):frames[i]=visual.render(i/r.FPS,1/r.FPS,100,sdk,visual.PARAMS)
        np.save(stage/'lights.npy',frames)
        samples=[]
        for pitch in (43,50):
            name=f'timpani_{pitch}'
            pcm=r.synthesize([r.Note(0,.30,pitch,58,'timpani')],r.RATE*3,stage,soundfont,name,
                             programs={'timpani':47},pans=PANS)
            pcm*=.36/max(float(np.max(np.abs(pcm))),1e-8)
            pcm[-r.RATE//4:]*=np.linspace(1,0,r.RATE//4)[:,None]
            r.save_wav(stage/f'{name}.wav',pcm)
            samples.append(dict(id=name,instrument='timpani',pitch=pitch,file=f'{name}.wav'))
        for path in stage.glob('*.mid'):path.unlink()
        manifest=dict(version=1,name=destination.name,title='Trepak — Fireworks',sample_rate=r.RATE,
                      fps=r.FPS,num_leds=100,duration_samples=duration,audio='backdrop.wav',lights='lights.npy',
                      sections=sections,samples=samples,score='score.json',note_count=len(notes),
                      visual_score=dict(independent=True,cues=visual.LIGHT_SCORE,musical_context=visual.MUSICAL_CONTEXT,
                                        source_sha256=hashlib.sha256(code.encode()).hexdigest()),
                      provenance=dict(composer='Pyotr Ilyich Tchaikovsky',source_note_count=len(source_notes()[0]),
                                      source_sha256=hashlib.sha256(SCORE.read_bytes()).hexdigest(),score_license='CC0 1.0',
                                      tempo_points=TEMPO,programs=PROGRAMS,percussion='new deterministic offline DSP',
                                      soundfont_sha256=hashlib.sha256(soundfont.read_bytes()).hexdigest()))
        (stage/'manifest.json').write_text(json.dumps(manifest,indent=2)+'\n')
        (stage/'score.json').write_text(json.dumps([vars(n) for n in notes],indent=2)+'\n')
        (stage/'percussion.json').write_text(json.dumps(percussion_events(),indent=2)+'\n')
        (stage/'light_score.py').write_text(code)
        (stage/'ATTRIBUTION.md').write_text((SCORE.parent/'ATTRIBUTION.md').read_text())
        load_bundle(stage);stage.rename(destination)
    with zipfile.ZipFile(destination.with_suffix('.zip'),'w',zipfile.ZIP_DEFLATED) as out:
        for path in sorted(destination.iterdir()):out.write(path,path.name)
    bundle=load_bundle(destination)
    report=dict(duration_s=duration/r.RATE,source_notes=len(source_notes()[0]),arranged_notes=len(notes),
                peak=float(np.max(np.abs(bundle.audio))),rms=float(np.sqrt(np.mean(bundle.audio**2))),
                final_chord_s=beat_seconds(FINAL),sections=[dict(name=s['name'],rms=float(np.sqrt(np.mean(bundle.audio[s['start']:s['end']]**2)))) for s in sections])
    (destination.parent/f'{destination.name}_levels.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps(report,indent=2),flush=True)
    if make_preview:print(r.preview(bundle,destination.parent,stimuli=[],volume=volume),flush=True)

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--soundfont',type=Path)
    p.add_argument('--out',type=Path,default=ROOT/'music/out/trepak_chromatic_fireworks')
    p.add_argument('--write-cues',action='store_true')
    p.add_argument('--no-preview',action='store_true')
    a=p.parse_args()
    if a.write_cues:write_cues()
    elif a.soundfont is None or not a.soundfont.is_file():p.error('explicit soundfont required')
    else:build(a.out,a.soundfont,not a.no_preview)
