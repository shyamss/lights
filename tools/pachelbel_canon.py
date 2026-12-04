#!/usr/bin/env python3
"""Render Pachelbel Canon in D for three violins and cello from the licensed Mutopia score."""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import sys
import tempfile
import zipfile
import subprocess

import numpy as np
import mido

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tools import music_build as renderer
from lightsd.music.bundle import load_bundle
from lightsd.sdk import SDK
from lightsd.validate import static_check

BPM = 55
BEAT = 60 / BPM
PROGRAMS = {'violin_one': 40, 'violin_two': 40, 'violin_three': 40, 'cello': 42}
PANS = {'violin_one': 36, 'violin_two': 64, 'violin_three': 92, 'cello': 58}
SCORE = ROOT / 'music/scores/pachelbel_canon/score.mid'
SOURCE_URL = 'https://www.mutopiaproject.org/ftp/PachelbelJ/Canon_per_3_Violini_e_Basso/'


def source_notes():
    midi=mido.MidiFile(SCORE)
    notes=[]; end=0
    for part,track in zip(PROGRAMS,list(midi.tracks)[1:]):
        tick=0;active={}
        for event in track:
            tick+=event.time
            beat=tick/midi.ticks_per_beat
            if event.type=='note_on' and event.velocity:
                key=(event.channel,event.note)
                if key in active: raise ValueError('overlapping source note')
                active[key]=beat
            elif event.type=='note_off' or (event.type=='note_on' and not event.velocity):
                at=active.pop((event.channel,event.note))
                notes.append((at,beat-at,event.note,part))
        if active: raise ValueError('unterminated source notes')
        end=max(end,tick/midi.ticks_per_beat)
    return sorted(notes),end


def compose():
    source,end=source_notes()
    assert end==225
    velocity={'violin_one':48,'violin_two':45,'violin_three':43,'cello':44}
    notes=[]
    for beat,length,pitch,part in source:
        phrase=2*np.sin(np.pi*(beat%8)/8)
        density_lift=2 if 72<=beat<168 else 0
        gate=.97 if part!='cello' else .91
        notes.append(renderer.Note(beat*BEAT,length*BEAT*gate,pitch,
                                   int(velocity[part]+phrase+density_lift),part))
    duration=round((end*BEAT+6)*renderer.RATE)
    blocks=[(0,8,'The ground'),(8,32,'The three entrances'),(32,56,'Interlaced variations'),
            (56,72,'Suspended arches'),(72,104,'The flowing cascades'),(104,136,'The woven garden'),
            (136,168,'Ornamental filigree'),(168,208,'The spacious procession'),
            (208,224,'The returning ground'),(224,230.5,'Together in D major')]
    sections=[dict(start=round(a*BEAT*renderer.RATE),end=round(b*BEAT*renderer.RATE),
                   name=title,bpm=BPM,instrument='violin_one',pitches=[74,78,81]) for a,b,title in blocks]
    sections[-1]['end']=duration
    return sorted(notes,key=lambda n:(n.t,n.instrument,n.pitch)),sections,duration


def credit_preview(path):
    # Keep score attribution visible in standalone previews and gallery excerpts.
    credit=path.with_suffix('.credits.txt')
    credit.write_text('Pachelbel - Canon in D | Score: Michael Fischer v. Mollard / Mutopia | CC BY 4.0\nhttps://creativecommons.org/licenses/by/4.0/ | Newly synthesized performance')
    output=path.with_name(path.stem+'_credited.mp4')
    font=Path('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf')
    if not font.is_file(): raise ValueError('preview credit font missing')
    encoder='/usr/bin/ffmpeg'
    subprocess.run([encoder,'-loglevel','error','-y','-i',str(path),'-vf',
                    f'drawtext=fontfile={font}:textfile={credit}:fontsize=17:fontcolor=0x999999:x=(w-text_w)/2:y=h-58',
                    '-c:v','libx264','-crf','22','-preset','fast','-c:a','copy',
                    '-metadata','artist=Johann Pachelbel; score engraved by Michael Fischer v. Mollard',
                    '-metadata','comment='+SOURCE_URL+' CC BY 4.0; new synthesized performance',
                    '-movflags','+faststart',str(output)],check=True)
    output.replace(path);credit.unlink()
    return path

def build(destination, soundfont, make_preview=True, volume=.30):
    if destination.exists():
        raise ValueError('output exists; choose a new bundle name')
    animation = ROOT / 'animations/pachelbel_canon_d.py'
    code = animation.read_text()
    report = static_check(code)
    if not report.ok:
        raise ValueError('; '.join(report.errors))
    if report.meta['name'] != destination.name:
        raise ValueError('animation and bundle names must match')
    spec = importlib.util.spec_from_file_location('canon_visual', animation)
    visual = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(visual)
    notes, sections, duration = compose()
    if abs(visual.MUSICAL_CONTEXT['duration'] - duration / renderer.RATE) > 1 / renderer.RATE:
        raise ValueError('visual and musical timelines differ in length')
    destination.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=destination.parent, prefix='.pachelbel-canon-') as tmp:
        stage = Path(tmp) / 'bundle'
        stage.mkdir()
        audio = renderer.synthesize(notes, duration, stage, soundfont, 'backdrop', programs=PROGRAMS, pans=PANS)
        centers, gains = [], []
        for section in sections:
            part = audio[section['start']:section['end']]
            rms = float(np.sqrt(np.mean(part * part)))
            centers.append((section['start'] + section['end']) / 2)
            gains.append(np.clip(.046 / max(rms, 1e-6), .5, 32))
        audio *= np.interp(np.arange(duration), centers, gains)[:, None]
        audio *= min(1, .30 / max(float(np.max(np.abs(audio))), 1e-9))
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
        for pitch in (74, 78, 81):
            name = f'violin_one_{pitch}'
            sample = renderer.synthesize([renderer.Note(0, .35, pitch, 48, 'violin_one')],
                                         renderer.RATE * 4, stage, soundfont, name,
                                         programs=PROGRAMS, pans=PANS)
            sample *= min(16, .4 / max(float(np.max(np.abs(sample))), 1e-9))
            sample[-renderer.RATE // 4:] *= np.linspace(1, 0, renderer.RATE // 4)[:, None]
            renderer.save_wav(stage / f'{name}.wav', sample)
            samples.append(dict(id=name, instrument='violin_one', pitch=pitch, file=f'{name}.wav'))
        manifest = dict(version=1, name=destination.name, title='Pachelbel Canon in D',
                        sample_rate=renderer.RATE, fps=renderer.FPS, num_leds=100,
                        duration_samples=duration, audio='backdrop.wav', lights='lights.npy',
                        sections=sections, samples=samples, score='score.json', note_count=len(notes),
                        visual_score=dict(independent=True, cues=visual.LIGHT_SCORE,
                                          musical_context=visual.MUSICAL_CONTEXT,
                                          source_sha256=hashlib.sha256(code.encode()).hexdigest()),
                        provenance=dict(original_composition=False, composer="Johann Pachelbel",
                                        score_source=SOURCE_URL, score_license="CC BY 4.0", engraver="Michael Fischer v. Mollard",
                                        score_sha256=hashlib.sha256(SCORE.read_bytes()).hexdigest(),
                                        programs=PROGRAMS, pans=PANS,
                                        soundfont_sha256=hashlib.sha256(soundfont.read_bytes()).hexdigest(),
                                        builder_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest()))
        (stage / 'manifest.json').write_text(json.dumps(manifest, indent=2) + '\n')
        (stage / 'score.json').write_text(json.dumps([vars(n) for n in notes], indent=2) + '\n')
        (stage / 'light_score.py').write_text(code)
        (stage / 'ATTRIBUTION.md').write_text((ROOT / 'music/scores/pachelbel_canon/ATTRIBUTION.md').read_text())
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
        print(credit_preview(renderer.preview(bundle, destination.parent, stimuli=[], volume=volume)), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--soundfont', type=Path, required=True)
    parser.add_argument('--out', type=Path, default=ROOT / 'music/out/pachelbel_canon_d')
    parser.add_argument('--preview-volume', type=float, default=.30)
    parser.add_argument('--no-preview', action='store_true')
    args = parser.parse_args()
    if not args.soundfont.is_file():
        parser.error('soundfont missing')
    build(args.out.resolve(), args.soundfont.resolve(), not args.no_preview, args.preview_volume)
