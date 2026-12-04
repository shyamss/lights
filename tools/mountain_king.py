#!/usr/bin/env python3
"""Build Grieg's complete Mountain King score with a chamber orchestra and cave procession."""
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

SCORE = ROOT / 'music/scores/mountain_king/score.mid'
ANIMATION = ROOT / 'animations/hall_of_the_mountain_king.py'
PROGRAMS = dict(bassoon=70, clarinet=71, violin=40, pizzicato=45, cello=42, bass=43, horn=60)
PANS = dict(bassoon=46, clarinet=82, violin=38, pizzicato=80, cello=86, bass=60, horn=56)
TEMPO = [(0, 138), (132, 138), (196, 154), (332, 180), (352, 180)]
PASSAGES = [(0, 'The sealed mountain'), (4, 'Footsteps in the passage'),
            (68, 'The procession returns'), (100, 'The hall awakens'),
            (132, 'The gathering court'), (164, 'The gates open'),
            (196, 'The wild pursuit'), (260, 'The whole mountain dances'),
            (292, 'The kings hammer'), (332, 'The last warning'),
            (340, 'The mountain holds its breath'), (348.75, 'The final blow')]


def beat_seconds(beat):
    """Integrate a linear seconds-per-quarter ramp, shared by sound and pixels."""
    total = 0.0
    for (a, bpm_a), (b, bpm_b) in zip(TEMPO, TEMPO[1:]):
        u = max(0.0, min(float(beat), b) - a)
        sa, sb = 60 / bpm_a, 60 / bpm_b
        total += u * sa + .5 * (sb - sa) * u * u / (b - a)
        if beat <= b:
            return total
    return total + max(0, beat - TEMPO[-1][0]) * 60 / TEMPO[-1][1]


def source_notes():
    midi = mido.MidiFile(SCORE)
    notes = []
    end = 0.0
    for hand, track in zip(('right', 'left'), midi.tracks[1:]):
        tick = 0
        active = defaultdict(deque)
        for event in track:
            tick += event.time
            beat = tick / midi.ticks_per_beat
            if event.type == 'note_on' and event.velocity:
                active[(event.channel, event.note)].append((beat, event.velocity))
            elif event.type == 'note_off' or (event.type == 'note_on' and not event.velocity):
                start, velocity = active[(event.channel, event.note)].popleft()
                notes.append((start, beat - start, event.note, velocity, hand))
        if any(active.values()):
            raise ValueError('unterminated source note')
        end = max(end, tick / midi.ticks_per_beat)
    return sorted(notes), end


def choreography_cues():
    source, _ = source_notes()
    groups = defaultdict(list)
    for beat, length, pitch, velocity, hand in source:
        if hand == 'right':
            groups[beat].append(pitch)
    melody = [(round(beat, 8), max(pitches)) for beat, pitches in sorted(groups.items())]
    # Finale blows: a pair of simultaneous high melody notes after each grace run.
    blows = [round(b, 8) for b, p in sorted(groups.items()) if b >= 292 and len(p) >= 2]
    return melody, blows


def write_cues():
    melody, blows = choreography_cues()
    values = dict(BEAT_TIMES=tuple(round(beat_seconds(b), 9) for b in range(353)),
                  MELODY=tuple(melody), BLOWS=tuple(blows))
    lines = ANIMATION.read_text().splitlines()
    for index, line in enumerate(lines):
        for key, value in values.items():
            if line.startswith(key + ' = '):
                lines[index] = key + ' = ' + repr(value)
    ANIMATION.write_text('\n'.join(lines) + '\n')


def compose():
    source, end = source_notes()
    notes = []
    for beat, length, pitch, velocity, hand in source:
        t = beat_seconds(beat)
        dur = max(.025, beat_seconds(beat + length) - t)
        # Keep every written note at its original pitch; only assign orchestral voices.
        if hand == 'right':
            voice = 'bassoon' if beat < 100 else ('clarinet' if beat < 196 else 'violin')
        else:
            voice = 'bass' if pitch < 36 else ('pizzicato' if beat < 132 else 'cello')
        lift = float(np.clip((beat - 100) / 180, 0, 1))
        v = int(np.clip(38 + velocity * .27 + lift * 14, 42, 82))
        notes.append(renderer.Note(t, dur, pitch, v, voice))
        if hand == 'right' and 164 <= beat < 196:
            notes.append(renderer.Note(t, dur, pitch, max(36, v - 15), 'violin'))
        # Broad, low-brass weight comes from real bass attacks, never invented harmony.
        if hand == 'left' and 196 <= beat < 340 and abs(beat - round(beat)) < .01 and pitch < 48:
            notes.append(renderer.Note(t, min(dur, .28), pitch + 24, max(36, v - 18), 'horn'))
    duration = round((beat_seconds(end) + 6) * renderer.RATE)
    sections = []
    for i, (beat, title) in enumerate(PASSAGES):
        stop = round(beat_seconds(PASSAGES[i + 1][0]) * renderer.RATE) if i + 1 < len(PASSAGES) else duration
        next_t = beat_seconds(beat + 1)
        bpm = min(180, 60 / (next_t - beat_seconds(beat)))
        sections.append(dict(start=round(beat_seconds(beat) * renderer.RATE), end=stop,
                             name=title, bpm=bpm, instrument='bassoon', pitches=[47, 50, 54]))
    return sorted(notes, key=lambda n: (n.t, n.instrument, n.pitch)), sections, duration


def build(destination, soundfont, make_preview=True, volume=.90):
    if destination.exists():
        raise ValueError('output exists; choose a new bundle name')
    code = ANIMATION.read_text()
    report = static_check(code)
    if not report.ok:
        raise ValueError('; '.join(report.errors))
    if report.meta['name'] != destination.name:
        raise ValueError('animation and bundle names must match')
    spec = importlib.util.spec_from_file_location('mountain_visual', ANIMATION)
    visual = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(visual)
    notes, sections, duration = compose()
    destination.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=destination.parent, prefix='.mountain-king-') as tmp:
        stage = Path(tmp) / 'bundle'
        stage.mkdir()
        audio = renderer.synthesize(notes, duration, stage, soundfont, 'backdrop', programs=PROGRAMS, pans=PANS)
        # One fixed gain preserves the composed crescendo and the sudden quiet coda.
        audio *= .42 / max(float(np.max(np.abs(audio))), 1e-9)
        audio[-renderer.RATE * 3:] *= np.linspace(1, 0, renderer.RATE * 3)[:, None]
        renderer.save_wav(stage / 'backdrop.wav', audio)
        sdk = SDK(100)
        frames = np.empty((int(np.ceil(duration * renderer.FPS / renderer.RATE)), 100, 3), np.uint8)
        for i in range(len(frames)):
            frames[i] = visual.render(i / renderer.FPS, 1 / renderer.FPS, 100, sdk, visual.PARAMS)
        np.save(stage / 'lights.npy', frames)
        samples = []
        for pitch in (47, 50, 54):
            name = f'bassoon_{pitch}'
            sample = renderer.synthesize([renderer.Note(0, .24, pitch, 55, 'bassoon')],
                                         renderer.RATE * 3, stage, soundfont, name,
                                         programs=PROGRAMS, pans=PANS)
            sample *= min(16, .4 / max(float(np.max(np.abs(sample))), 1e-9))
            sample[-renderer.RATE // 4:] *= np.linspace(1, 0, renderer.RATE // 4)[:, None]
            renderer.save_wav(stage / f'{name}.wav', sample)
            samples.append(dict(id=name, instrument='bassoon', pitch=pitch, file=f'{name}.wav'))
        manifest = dict(version=1, name=destination.name, title='In the Hall of the Mountain King',
                        sample_rate=renderer.RATE, fps=renderer.FPS, num_leds=100,
                        duration_samples=duration, audio='backdrop.wav', lights='lights.npy',
                        sections=sections, samples=samples, score='score.json', note_count=len(notes),
                        visual_score=dict(independent=True, cues=visual.LIGHT_SCORE,
                                          musical_context=visual.MUSICAL_CONTEXT,
                                          source_sha256=hashlib.sha256(code.encode()).hexdigest()),
                        provenance=dict(original_composition=False, composer='Edvard Grieg',
                                        score_source='https://www.mutopiaproject.org/cgibin/piece-info.cgi?id=1888',
                                        score_license='Public Domain', typesetter='Coyau',
                                        source_note_count=len(source_notes()[0]),
                                        score_sha256=hashlib.sha256(SCORE.read_bytes()).hexdigest(),
                                        tempo_points=TEMPO, programs=PROGRAMS, pans=PANS,
                                        soundfont_sha256=hashlib.sha256(soundfont.read_bytes()).hexdigest(),
                                        builder_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest()))
        (stage / 'manifest.json').write_text(json.dumps(manifest, indent=2) + '\n')
        (stage / 'score.json').write_text(json.dumps([vars(n) for n in notes], indent=2) + '\n')
        (stage / 'light_score.py').write_text(code)
        (stage / 'ATTRIBUTION.md').write_text((SCORE.parent / 'ATTRIBUTION.md').read_text())
        load_bundle(stage)
        stage.rename(destination)
    bundle = load_bundle(destination)
    archive = destination.with_suffix('.zip')
    with zipfile.ZipFile(archive, 'w', zipfile.ZIP_DEFLATED) as output:
        for path in sorted(destination.iterdir()):
            output.write(path, path.name)
    levels = dict(title=bundle.manifest['title'], duration_s=duration / renderer.RATE,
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
    parser.add_argument('--soundfont', type=Path)
    parser.add_argument('--out', type=Path, default=ROOT / 'music/out/hall_of_the_mountain_king')
    parser.add_argument('--preview-volume', type=float, default=.90)
    parser.add_argument('--no-preview', action='store_true')
    parser.add_argument('--write-cues', action='store_true')
    args = parser.parse_args()
    if args.write_cues:
        write_cues()
    else:
        if args.soundfont is None or not args.soundfont.is_file():
            parser.error('explicit soundfont path required')
        build(args.out.resolve(), args.soundfont.resolve(), not args.no_preview, args.preview_volume)
