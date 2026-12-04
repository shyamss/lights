#!/usr/bin/env python3
"""Render Debussy Clair de lune from the public-domain Mutopia score."""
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
import mido

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tools import music_build as renderer
from lightsd.music.bundle import load_bundle
from lightsd.sdk import SDK
from lightsd.validate import static_check

BPM = 48
BEAT = 60 / BPM
PROGRAMS = {'piano': 0}
PANS = {'piano': 64}
SCORE = ROOT / 'music/scores/debussy_clair_de_lune.mid'
SOURCE_URL = 'https://www.mutopiaproject.org/ftp/DebussyC/L75/debussy_Ste_Bergamesq_Clair/'


def source_notes():
    midi = mido.MidiFile(SCORE)
    active, notes, tick = {}, [], 0
    for event in mido.merge_tracks(midi.tracks):
        tick += event.time
        beat = tick / midi.ticks_per_beat / 1.5
        if event.type == 'note_on' and event.velocity:
            active.setdefault((event.channel,event.note),[]).append(beat)
        elif event.type == 'note_off' or (event.type == 'note_on' and not event.velocity):
            key = (event.channel,event.note)
            if key not in active or not active[key]:
                raise ValueError('unmatched note off in source score')
            start = active[key].pop(0)
            notes.append((start,beat-start,event.note))
    if any(active.values()):
        raise ValueError('unterminated source notes')
    return sorted(notes), tick / midi.ticks_per_beat / 1.5


def compose():
    source, end_beat = source_notes()
    assert end_beat == 215
    notes = []
    # A modest phrase swell and lighter bass shape a new, quiet piano performance.
    for beat, length, pitch in source:
        swell = 3 * np.sin(np.pi * (beat % 12) / 12)
        middle = 4 if 78 <= beat < 150 else 0
        register = 3 if pitch >= 72 else (-5 if pitch < 48 else 0)
        closing = -4 if beat >= 198 else 0
        velocity = int(41 + swell + middle + register + closing)
        notes.append(renderer.Note(beat*BEAT,length*BEAT,pitch,velocity,'piano'))
    # Merge overlapping unisons across the two staves; rearticulated notes stay separate.
    merged = []
    for pitch in sorted({n.pitch for n in notes}):
        voice = sorted((n for n in notes if n.pitch == pitch), key=lambda n:n.t)
        for note in voice:
            if merged and merged[-1].pitch == pitch and note.t < merged[-1].t + merged[-1].dur - 1e-8:
                last = merged[-1]
                last.dur = max(last.t+last.dur,note.t+note.dur)-last.t
                last.velocity = max(last.velocity,note.velocity)
            else:
                merged.append(note)
    duration = round((end_beat*BEAT+5)*renderer.RATE)
    blocks=[(0,27,'Moon above the bank'),(27,78,'Fireflies answer'),
            (78,126,'Silver current'),(126,150,'A luminous grove'),
            (150,195,'The moon returns'),(195,219,'Home along the moonpath')]
    sections=[dict(start=round(a*BEAT*renderer.RATE),end=round(b*BEAT*renderer.RATE),
                   name=title,bpm=BPM,instrument='piano',pitches=[73,77,80])
              for a,b,title in blocks]
    sections[-1]['end']=duration
    return sorted(merged,key=lambda n:(n.t,n.pitch)),sections,duration

def build(destination, soundfont, make_preview=True, volume=.75):
    if destination.exists():
        raise ValueError('output exists; choose a new bundle name')
    animation = ROOT / 'animations/clair_de_lune_for_fireflies.py'
    code = animation.read_text()
    report = static_check(code)
    if not report.ok:
        raise ValueError('; '.join(report.errors))
    if report.meta['name'] != destination.name:
        raise ValueError('animation and bundle names must match')
    spec = importlib.util.spec_from_file_location('firefly_visual', animation)
    visual = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(visual)
    notes, sections, duration = compose()
    if abs(visual.MUSICAL_CONTEXT['duration'] - duration / renderer.RATE) > 1 / renderer.RATE:
        raise ValueError('visual and musical timelines differ in length')
    destination.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=destination.parent, prefix='.clair-fireflies-') as tmp:
        stage = Path(tmp) / 'bundle'
        stage.mkdir()
        audio = renderer.synthesize(notes, duration, stage, soundfont, 'backdrop', programs=PROGRAMS, pans=PANS)
        centers, gains = [], []
        for section in sections:
            part = audio[section['start']:section['end']]
            rms = float(np.sqrt(np.mean(part * part)))
            centers.append((section['start'] + section['end']) / 2)
            gains.append(np.clip(.024 / max(rms, 1e-6), .5, 32))
        audio *= np.interp(np.arange(duration), centers, gains)[:, None]
        audio *= min(1, .18 / max(float(np.max(np.abs(audio))), 1e-9))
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
        for pitch in (73, 77, 80):
            name = f'piano_{pitch}'
            sample = renderer.synthesize([renderer.Note(0, .35, pitch, 48, 'piano')],
                                         renderer.RATE * 4, stage, soundfont, name,
                                         programs=PROGRAMS, pans=PANS)
            sample *= min(16, .4 / max(float(np.max(np.abs(sample))), 1e-9))
            sample[-renderer.RATE // 4:] *= np.linspace(1, 0, renderer.RATE // 4)[:, None]
            renderer.save_wav(stage / f'{name}.wav', sample)
            samples.append(dict(id=name, instrument='piano', pitch=pitch, file=f'{name}.wav'))
        manifest = dict(version=1, name=destination.name, title='Clair de Lune for Fireflies',
                        sample_rate=renderer.RATE, fps=renderer.FPS, num_leds=100,
                        duration_samples=duration, audio='backdrop.wav', lights='lights.npy',
                        sections=sections, samples=samples, score='score.json', note_count=len(notes),
                        visual_score=dict(independent=True, cues=visual.LIGHT_SCORE,
                                          musical_context=visual.MUSICAL_CONTEXT,
                                          source_sha256=hashlib.sha256(code.encode()).hexdigest()),
                        provenance=dict(original_composition=False, composer="Claude Debussy",
                                        score_source=SOURCE_URL, score_license="Public Domain",
                                        score_sha256=hashlib.sha256(SCORE.read_bytes()).hexdigest(),
                                        programs=PROGRAMS, pans=PANS,
                                        soundfont_sha256=hashlib.sha256(soundfont.read_bytes()).hexdigest(),
                                        builder_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest()))
        (stage / 'manifest.json').write_text(json.dumps(manifest, indent=2) + '\n')
        (stage / 'score.json').write_text(json.dumps([vars(n) for n in notes], indent=2) + '\n')
        (stage / 'light_score.py').write_text(code)
        (stage / 'ATTRIBUTION.md').write_text((ROOT / 'music/scores/README.md').read_text())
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
    parser.add_argument('--out', type=Path, default=ROOT / 'music/out/clair_de_lune_for_fireflies')
    parser.add_argument('--preview-volume', type=float, default=.75)
    parser.add_argument('--no-preview', action='store_true')
    args = parser.parse_args()
    if not args.soundfont.is_file():
        parser.error('soundfont missing')
    build(args.out.resolve(), args.soundfont.resolve(), not args.no_preview, args.preview_volume)
