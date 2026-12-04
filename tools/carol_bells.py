#!/usr/bin/env python3
"""Carol of the Bells: an original cinematic instrumental arrangement of Shchedryk."""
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
from scipy import signal
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tools import music_build as r
from lightsd.music.bundle import load_bundle
from lightsd.sdk import SDK
from lightsd.validate import static_check

BPM = 132
BEAT = 60 / BPM
BARS = 112
DURATION = round((BARS * 3 * BEAT + 6) * r.RATE)
PROGRAMS = {'celesta': 8, 'harp': 46, 'strings': 48, 'violin': 40,
            'cello': 42, 'horn': 60, 'bells': 14, 'bass': 43, 'timpani': 47}
PANS = {'celesta': 82, 'harp': 31, 'strings': 64, 'violin': 39, 'cello': 91,
        'horn': 76, 'bells': 57, 'bass': 64, 'timpani': 69}
# Nearest-voiced Dm / C / Bbmaj7 / A(sus)-A, not parallel root-position blocks.
CHORDS = [(50, 57, 62, 65), (48, 55, 60, 64), (46, 57, 62, 65), (45, 57, 61, 64),
          (43, 58, 62, 67), (50, 57, 62, 65), (46, 58, 62, 65), (45, 57, 61, 64)]
FORM = [('The first lantern', 0, 8), ('The turning mechanism', 8, 24),
        ('Above the winter city', 24, 40), ('The suspended hour', 40, 56),
        ('Stairs of light', 56, 72), ('The cathedral opens', 72, 96),
        ('One bell remains', 96, 112)]
MOTIF = [(0, 1, 77), (1, .5, 76), (1.5, .5, 77), (2, 1, 74)]
# New soaring development, preserving the quarter/eighth/eighth/quarter identity.
UPPER = [(81, 79, 81, 77), (81, 79, 81, 77), (82, 81, 79, 77), (81, 79, 76, 73),
         (86, 86, 86, 84, 82), (81, 81, 81, 79, 77),
         (79, 79, 79, 81, 79), (76, 76, 76, 73, 73)]

def compose():
    notes = []
    def add(b, dur, pitch, vel, inst, gate=.92):
        notes.append(r.Note(round(b * BEAT, 9), dur * BEAT * gate, pitch,
                            max(1, min(110, round(vel))), inst))
    for bar in range(BARS):
        b = bar * 3
        chord = CHORDS[(bar // 2) % 8]
        root = chord[0]
        shadow = 40 <= bar < 56
        peak = 72 <= bar < 96
        outro = bar >= 96
        # Phrase arches are audible; build grows continuously instead of jumping.
        growth = min(1, max(0, (bar - 56) / 16))
        energy = (0.50 if bar < 8 else .72 if bar < 24 else .84 if bar < 40
                  else .48 if shadow else .60 + .32 * growth if bar < 72
                  else .94 if peak else max(.30, .78 - (bar - 96) * .035))
        energy *= .94 + .06 * np.sin(np.pi * (bar % 8) / 8)
        final = bar >= 108
        if final:
            chord, root = (50, 57, 62, 65), 50
        if bar == 111:
            for inst, pitches, vel in [('harp', (50, 57, 62, 65, 74), 49),
                                       ('strings', (50, 57, 62, 65), 42),
                                       ('bells', (74,), 40), ('bass', (38,), 42)]:
                for p in pitches:
                    add(b, 2.7, p, vel, inst)
            continue
        # Recognizable four-note theme; octave and carrier develop with the form.
        if not (outro and bar % 4 == 3):
            inst = 'celesta' if bar < 24 or shadow or outro else 'violin'
            octave = -12 if shadow or bar < 4 else 0
            if 24 <= bar < 40 or peak:
                pattern = UPPER[(bar - (72 if peak else 24)) % 8]
                rhythm = [(0, 1), (1, .5), (1.5, .5), (2, 1)] if len(pattern) == 4 else [(0, 1), (1, .5), (1.5, .5), (2, .5), (2.5, .5)]
                for (at, length), pitch in zip(rhythm, pattern):
                    add(b + at, length, pitch, 74 * energy, inst, .96)
            else:
                for k, (at, length, p) in enumerate(MOTIF):
                    add(b + at, length, p + octave, (67 + (5 if k == 0 else 0)) * energy, inst, .83)
        # Pulsing inner voice remains the ostinato when the upper melody opens.
        if 8 <= bar < 96 and not shadow:
            for k, (at, length, p) in enumerate(MOTIF):
                add(b + at, length, p - 12, (54 if peak else 47) * energy, 'celesta', .72)
        # Harp: six eighths, with rising/falling phrase contour and a real release.
        if bar % 4 != 3 and bar < 108:
            pattern = [chord[1], chord[2], chord[3], chord[2] + 12, chord[3], chord[2]]
            if bar % 8 >= 4:
                pattern = pattern[::-1]
            for k, p in enumerate(pattern):
                if shadow and k not in (0, 3):
                    continue
                add(b + k * .5, .47, p, (44 + k % 3 * 3) * energy, 'harp')
        # Four independently voiced held parts, with breathing at phrase ends.
        if bar >= 4 and bar % 2 == 0:
            for p in chord[1:]:
                add(b, 5.6 if bar % 8 != 6 else 4.8, p, 52 * energy, 'strings', .98)
        # Cello sings a separate moving bass line with an upbeat approach.
        if 16 <= bar < 108 and not shadow:
            add(b, 1.8, root, 60 * energy, 'cello')
            add(b + 2, .48, chord[1] - 12, 48 * energy, 'cello')
            target = CHORDS[((bar + 1) // 2) % 8][0]
            approach = target + (1 if root >= target else -1)
            add(b + 2.5, .46, approach, 44 * energy, 'cello')
        if bar >= 8 and bar % 2 == 0:
            add(b, 5.5, root - 12, 55 * energy, 'bass')
        # Horn answers, rather than doubles every melodic attack.
        if (24 <= bar < 40 or 64 <= bar < 96) and bar % 4 in (0, 2):
            for at, p in ((0, chord[2]), (1.5, chord[3])):
                add(b + at, 1.35, p, 52 * energy, 'horn', .97)
        if (bar >= 8 and bar % 8 == 0) or (peak and bar % 4 == 0):
            add(b, 2.7, 74 if bar % 16 == 0 else 69, 47 * energy, 'bells')
        if 64 <= bar < 96 and bar % 4 == 0:
            add(b, .9, root - 12, 45 * energy, 'timpani')
        # Airy harmonic islands in the suspended middle, no ostinato underlay.
        if shadow and bar % 4 == 0:
            for k, p in enumerate((chord[2] + 12, chord[3] + 12, chord[1] + 12)):
                add(b + k, 2.0, p, 33, 'harp')
    sections = [dict(name=name, start=round(start * 3 * BEAT * r.RATE),
                     end=round(end * 3 * BEAT * r.RATE), bpm=BPM,
                     instrument='celesta', pitches=[74, 77, 81]) for name, start, end in FORM]
    sections[-1]['end'] = DURATION
    return sorted(notes, key=lambda n: (n.t, n.instrument, n.pitch)), sections, DURATION


def build(destination, soundfont, make_preview=True, volume=1.0):
    if destination.exists():
        raise ValueError('immutable bundle exists; choose a new output name')
    animation = ROOT / 'animations/carol_bells_emerald.py'
    code = animation.read_text()
    report = static_check(code)
    if not report.ok:
        raise ValueError(report.errors)
    if report.meta['name'] != destination.name:
        raise ValueError('animation and bundle names must match')
    spec = importlib.util.spec_from_file_location('carol_visual', animation)
    visual = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(visual)
    notes, sections, duration = compose()
    destination.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=destination.parent, prefix='.carol-') as tmp:
        stage = Path(tmp) / 'bundle'
        stage.mkdir()
        audio = np.zeros((duration, 2), np.float32)
        balances = {'celesta': .72, 'harp': .52, 'strings': .82, 'violin': .65,
                    'cello': .78, 'horn': .44, 'bells': .40, 'bass': .70, 'timpani': .42}
        for inst in PROGRAMS:
            print('Rendering', inst, flush=True)
            stem = r.synthesize([n for n in notes if n.instrument == inst], duration, stage,
                                soundfont, inst, programs={inst: PROGRAMS[inst]}, pans=PANS)
            audio += stem * balances[inst]
            del stem
        # A dark hall with sparse early reflections: preserve the bell articulation.
        for delay, gain in ((.071, .12), (.137, .08), (.239, .045), (.383, .025)):
            d = round(delay * r.RATE)
            audio[d:] += audio[:-d, ::-1].copy() * gain
        audio = signal.sosfilt(signal.butter(2, 32, 'highpass', fs=r.RATE, output='sos'), audio, axis=0).astype(np.float32)
        audio *= .44 / max(float(np.max(np.abs(audio))), 1e-8)
        fade = np.minimum(1, np.minimum(np.arange(duration) / (.08 * r.RATE),
                                      (duration - 1 - np.arange(duration)) / (4 * r.RATE)))
        audio *= fade[:, None]
        r.save_wav(stage / 'backdrop.wav', audio)
        del audio
        sdk = SDK(100)
        frames = np.empty((int(np.ceil(duration * r.FPS / r.RATE)), 100, 3), np.uint8)
        for i in range(len(frames)):
            frames[i] = visual.render(i / r.FPS, 1 / r.FPS, 100, sdk, visual.PARAMS)
        np.save(stage / 'lights.npy', frames)
        samples = []
        for pitch in (74, 77, 81):
            name = f'celesta_{pitch}'
            sample = r.synthesize([r.Note(0, .35, pitch, 52, 'celesta')], r.RATE * 4,
                                  stage, soundfont, name, programs={'celesta': 8}, pans=PANS)
            sample *= .35 / max(float(np.max(np.abs(sample))), 1e-8)
            sample[-r.RATE // 4:] *= np.linspace(1, 0, r.RATE // 4)[:, None]
            r.save_wav(stage / f'{name}.wav', sample)
            samples.append(dict(id=name, instrument='celesta', pitch=pitch, file=f'{name}.wav'))
        for path in stage.glob('*.mid'):
            path.unlink()
        manifest = dict(version=1, name=destination.name, title='Carol of the Bells — The Emerald Cathedral',
                        sample_rate=r.RATE, fps=r.FPS, num_leds=100, duration_samples=duration,
                        audio='backdrop.wav', lights='lights.npy', sections=sections, samples=samples,
                        score='score.json', note_count=len(notes),
                        visual_score=dict(independent=True, cues=visual.LIGHT_SCORE,
                                          musical_context=visual.MUSICAL_CONTEXT,
                                          source_sha256=hashlib.sha256(code.encode()).hexdigest()),
                        provenance=dict(source='Leontovych: Shchedryk; new instrumental arrangement and development',
                                        programs=PROGRAMS, pans=PANS,
                                        soundfont_sha256=hashlib.sha256(soundfont.read_bytes()).hexdigest(),
                                        builder_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest()))
        (stage / 'manifest.json').write_text(json.dumps(manifest, indent=2) + '\n')
        (stage / 'score.json').write_text(json.dumps([vars(n) for n in notes], indent=2) + '\n')
        (stage / 'light_score.py').write_text(code)
        load_bundle(stage)
        stage.rename(destination)
    archive = destination.with_suffix('.zip')
    with zipfile.ZipFile(archive, 'w', zipfile.ZIP_DEFLATED) as out:
        for path in sorted(destination.iterdir()):
            out.write(path, path.name)
    bundle = load_bundle(destination)
    levels = dict(duration_s=duration / r.RATE, notes=len(notes), peak=float(np.max(np.abs(bundle.audio))),
                  rms=float(np.sqrt(np.mean(bundle.audio ** 2))),
                  sections=[dict(name=s['name'], rms=float(np.sqrt(np.mean(bundle.audio[s['start']:s['end']] ** 2)))) for s in sections])
    (destination.parent / f'{destination.name}_levels.json').write_text(json.dumps(levels, indent=2) + '\n')
    print(json.dumps(levels, indent=2), flush=True)
    if make_preview:
        print(r.preview(bundle, destination.parent, stimuli=[], volume=volume), flush=True)

if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--soundfont', type=Path, required=True)
    p.add_argument('--out', type=Path, default=ROOT / 'music/out/carol_bells_emerald')
    p.add_argument('--no-preview', action='store_true')
    a = p.parse_args()
    build(a.out, a.soundfont, not a.no_preview)
