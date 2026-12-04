#!/usr/bin/env python3
"""Build the calm Quiet Hours music bundle on the dev PC (FluidSynth + ffmpeg)."""
from __future__ import annotations

import argparse
from dataclasses import dataclass
import hashlib
import json
import math
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import zipfile

import numpy as np
from scipy import signal
from scipy.io import wavfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from lightsd.music.bundle import load_bundle
from lightsd.music.transport import Transport
from lightsd.strip_video import StripRenderer, LayoutRenderer
from lightsd.layout import Layout

RATE, FPS, N, BPM = 48000, 60, 100, 72
PROGRAMS = {'piano': 0, 'harp': 46, 'celesta': 8, 'strings': 48}
COLORS = {'piano': (180, 125, 65), 'harp': (70, 160, 130),
          'celesta': (110, 150, 190), 'strings': (35, 60, 100)}


@dataclass
class Note:
    t: float
    dur: float
    pitch: int
    velocity: int
    instrument: str


def vlq(value):
    out = [value & 127]
    while value > 127:
        value >>= 7
        out.insert(0, (value & 127) | 128)
    return bytes(out)


def write_midi(notes, path, programs=None, pans=None):
    programs = programs or PROGRAMS
    events = []
    channels = {name: i for i, name in enumerate(programs)}
    for instrument, program in programs.items():
        ch = channels[instrument]
        events.extend([(0, 0, bytes([0xC0 | ch, program])),
                       (0, 0, bytes([0xB0 | ch, 7, 45 if instrument == 'strings' else 90]))])
        if pans and instrument in pans:
            events.append((0, 0, bytes([0xB0 | ch, 10, pans[instrument]])))
    for note in notes:
        ch = channels[note.instrument]
        events.extend([(round(note.t * 1920), 1, bytes([0x90 | ch, note.pitch, note.velocity])),
                       (round((note.t + note.dur) * 1920), 0, bytes([0x80 | ch, note.pitch, 0]))])
    data, previous = bytearray(b'\x00\xff\x51\x03\x07\xa1\x20'), 0
    for tick, _, message in sorted(events, key=lambda e: (e[0], e[1])):
        data += vlq(tick - previous) + message
        previous = tick
    data += b'\x00\xff\x2f\x00'
    path.write_bytes(b'MThd' + struct.pack('>IHHH', 6, 0, 1, 960) + b'MTrk' + struct.pack('>I', len(data)) + data)


def synthesize(notes, length, directory, soundfont, name, programs=None, pans=None):
    mid, raw = directory / f'{name}.mid', directory / f'{name}.dry.wav'
    write_midi(notes, mid, programs=programs, pans=pans)
    subprocess.run(['fluidsynth', '-ni', '-q', '-R', '0', '-C', '0', '-g', '0.3',
                    '-r', str(RATE), '-F', str(raw), str(soundfont), str(mid)], check=True)
    rate, pcm = wavfile.read(raw)
    if rate != RATE or pcm.ndim != 2 or pcm.dtype != np.int16:
        raise ValueError('unexpected FluidSynth output format')
    audio = pcm.astype(np.float32) / 32768
    audio = np.pad(audio, ((0, max(0, length - len(audio))), (0, 0)))[:length]
    audio = signal.sosfilt(signal.butter(2, 4200, fs=RATE, output='sos'), audio, axis=0).astype(np.float32)
    # A short, low-level room tail, without saturation or dramatic filter sweeps.
    rng = np.random.default_rng(17)
    ir = rng.normal(size=(RATE, 2)).astype(np.float32)
    ir *= np.exp(-np.arange(RATE)[:, None] / (RATE * 0.22))
    ir = signal.sosfilt(signal.butter(1, 2800, fs=RATE, output='sos'), ir, axis=0)
    ir /= np.sqrt(np.sum(ir * ir, axis=0))
    for channel in range(2):
        audio[:, channel] += signal.fftconvolve(audio[:, channel], ir[:, channel])[:length] * 0.12
    raw.unlink()
    return audio


def quiet_score():
    beat = 60 / BPM
    notes, sections = [], []
    instruments = ['piano', 'harp', 'celesta', 'piano']
    labels = ['Still water', 'Lantern garden', 'Evening stars', 'Homeward']
    # D-major colors, slow harmonic rhythm, and space between phrases.
    chords = [(50, 54, 57), (47, 50, 54), (43, 47, 50), (45, 49, 52)]
    motif = [(0, 74), (2.5, 78), (5, 76), (8, 73), (11, 74)]
    for movement, instrument in enumerate(instruments):
        origin = movement * 32 * beat
        sections.append(dict(start=round(origin * RATE), end=round((origin + 32 * beat) * RATE),
                             name=labels[movement], bpm=BPM, instrument=instrument, pitches=[74, 78, 81]))
        for bar, chord in enumerate(chords):
            start = origin + bar * 8 * beat
            for pitch in chord:
                notes.append(Note(start, 7.5 * beat, pitch, 40, 'strings'))
            for offset, pitch in [(0, chord[0] + 12), (3, chord[1] + 12), (6, chord[2] + 12)]:
                notes.append(Note(start + offset * beat, 1.6 * beat, pitch, 43, 'harp'))
        for phrase in (0, 16):
            for offset, pitch in motif:
                notes.append(Note(origin + (phrase + offset) * beat, 1.7 * beat,
                                  pitch, 50 if movement != 2 else 43, instrument))
    duration = round((128 * beat + 4) * RATE)
    sections[-1]['end'] = duration
    return notes, sections, duration


def light_score(notes, sections, duration):
    frames = math.ceil(duration * FPS / RATE)
    out = np.zeros((frames, N, 3), np.uint8)
    idx = np.arange(N)
    active, cursor = [], 0
    notes = sorted(notes, key=lambda n: n.t)
    backgrounds = [(1, 2, 5), (1, 4, 3), (2, 2, 6), (4, 2, 1)]
    for frame in range(frames):
        t = frame / FPS
        while cursor < len(notes) and notes[cursor].t <= t:
            active.append(notes[cursor])
            cursor += 1
        bg = np.asarray(backgrounds[0], float)
        for section, color in zip(sections[1:], backgrounds[1:]):
            k = np.clip((t - section['start'] / RATE + 2) / 4, 0, 1)
            bg = bg * (1 - k) + np.asarray(color) * k
        image = np.tile(bg, (N, 1))
        active = [n for n in active if t < n.t + n.dur + 2]
        for note in active:
            age = t - note.t
            position = np.clip((note.pitch - 36) / 60 * (N - 1), 0, N - 1)
            if note.instrument == 'strings':
                level = min(1, age / 1.5) * max(0, min(1, (note.dur + 2 - age) / 2)) * 0.15
                width = 5
            else:
                level = math.exp(-age * 1.5) * 0.65
                width = 1.2
            image += np.exp(-((idx - position) / width) ** 2)[:, None] * np.asarray(COLORS[note.instrument]) * level
        fade = min(1, t / 2, (duration / RATE - t) / 4)
        out[frame] = np.clip(image * max(0, fade), 0, 255)
    return out


def save_wav(path, audio):
    wavfile.write(path, RATE, (np.clip(audio, -0.95, 0.95) * 32767).astype('<i2'))


def preview(bundle, directory, stimuli=None, volume=0.25):
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    # Parallel builders must not share preview.wav or the silent video. Publish
    # only the completed muxed file, leaving an existing preview intact on error.
    with tempfile.TemporaryDirectory(dir=directory, prefix='.preview-') as tmp:
        result = _preview(bundle, Path(tmp), stimuli=stimuli, volume=volume)
        destination = directory / result.name
        result.replace(destination)
    return destination


def _preview(bundle, directory, stimuli=None, volume=0.25):
    transport = Transport(bundle, volume=volume)
    n=bundle.lights.shape[1]
    layout=Layout(n,bundle.manifest.get('branches'))
    renderer = LayoutRenderer(layout)
    scaled_height=96*len(layout.branches)
    canvas_height=max(400,scaled_height+64)
    canvas_y=(canvas_height-scaled_height)//2
    path = directory / f'{bundle.name}_preview.mp4'
    temporary = directory / 'preview.wav'
    frames = math.ceil(len(bundle.audio) * FPS / RATE)
    count = RATE // FPS
    # Preview exercises the same transport as live playback, with marked manual stimuli.
    if stimuli is None:
        stimuli = [8, 28, 49, 72, 94]
    blocks = []
    proc = subprocess.Popen(['ffmpeg', '-loglevel', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb24',
                             '-s', f'{renderer.width}x{renderer.height}', '-r', str(FPS), '-i', '-',
                             '-vf', f'scale=1600:{scaled_height}:flags=lanczos,pad=1600:{canvas_height}:0:{canvas_y}:black',
                             '-c:v', 'libx264', '-crf', '20', '-pix_fmt', 'yuv420p',
                             str(directory / 'preview-silent.mp4')], stdin=subprocess.PIPE)
    try:
        for frame in range(frames):
            if any(frame == round(t * FPS) for t in stimuli):
                transport.trigger(0.4)
            position = transport.cursor
            blocks.append(transport.mix(min(count, len(bundle.audio) - position)))
            rgb = np.frombuffer(transport.pixels(position), np.uint8).reshape(n, 3)
            proc.stdin.write(renderer.frame(rgb).tobytes())
    finally:
        proc.stdin.close()
    if proc.wait():
        raise RuntimeError('preview video encoding failed')
    save_wav(temporary, np.concatenate(blocks))
    subprocess.run(['ffmpeg', '-loglevel', 'error', '-y', '-i', str(directory / 'preview-silent.mp4'),
                    '-i', str(temporary), '-c:v', 'copy', '-c:a', 'aac', '-b:a', '192k',
                    '-shortest', '-movflags', '+faststart', str(path)], check=True)
    (directory / 'preview-silent.mp4').unlink()
    temporary.unlink()
    return path


def build(destination, soundfont, make_preview=True):
    if destination.exists():
        raise ValueError('output bundle already exists; choose a new --out directory')
    destination.parent.mkdir(parents=True, exist_ok=True)
    notes, sections, duration = quiet_score()
    with tempfile.TemporaryDirectory(dir=destination.parent, prefix='.music-build-') as temp:
        stage = Path(temp)
        audio = synthesize(notes, duration, stage, soundfont, 'backdrop')
        centers, gains = [], []
        for section in sections:
            chunk = audio[section['start']:section['end']]
            rms = float(np.sqrt(np.mean(chunk * chunk)))
            centers.append((section['start'] + section['end']) / 2)
            gains.append(min(32.0, 0.055 / max(rms, 1e-6)))
        audio *= np.interp(np.arange(duration), centers, gains)[:, None]
        audio *= min(1, 0.22 / max(float(np.max(np.abs(audio))), 1e-9))
        fade = np.minimum(1, np.minimum(np.arange(duration) / (2 * RATE),
                                       (duration - 1 - np.arange(duration)) / (4 * RATE)))
        audio *= fade[:, None]
        save_wav(stage / 'backdrop.wav', audio)
        np.save(stage / 'lights.npy', light_score(notes, sections, duration))
        samples = []
        for instrument in ('piano', 'harp', 'celesta'):
            for pitch in (74, 78, 81):
                key = f'{instrument}_{pitch}'
                sample = synthesize([Note(0, 0.35, pitch, 60, instrument)], RATE * 4,
                                    stage, soundfont, key)
                peak = max(float(np.max(np.abs(sample))), 1e-6)
                sample *= min(8, 0.45 / peak)
                sample[-RATE // 4:] *= np.linspace(1, 0, RATE // 4)[:, None]
                save_wav(stage / f'{key}.wav', sample)
                samples.append(dict(id=key, file=f'{key}.wav', instrument=instrument, pitch=pitch))
        meta = dict(version=1, name=destination.name, sample_rate=RATE, fps=FPS, num_leds=N,
                    duration_samples=duration, audio='backdrop.wav', lights='lights.npy',
                    sections=sections, samples=samples, title='Quiet Hours',
                    provenance=dict(soundfont_sha256=hashlib.sha256(soundfont.read_bytes()).hexdigest(),
                                    builder_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest()),
                    notes=[vars(note) for note in notes])
        (stage / 'manifest.json').write_text(json.dumps(meta, indent=2) + '\n')
        load_bundle(stage)
        stage.rename(destination)
    bundle = load_bundle(destination)
    archive = destination.with_suffix('.zip')
    with zipfile.ZipFile(archive, 'w', compression=zipfile.ZIP_DEFLATED) as z:
        for path in sorted(destination.iterdir()):
            z.write(path, path.name)
    report = dict(duration_s=duration / RATE, peak=float(np.max(np.abs(bundle.audio))),
                  rms_by_movement=[dict(name=s['name'], rms=float(np.sqrt(np.mean(
                      bundle.audio[s['start']:s['end']] ** 2)))) for s in sections],
                  default_volume=0.25, archive=str(archive), bytes=archive.stat().st_size)
    (destination.parent / f'{destination.name}_levels.json').write_text(json.dumps(report, indent=2) + '\n')
    print(json.dumps(report, indent=2), flush=True)
    if make_preview:
        print(preview(bundle, destination.parent), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--soundfont', type=Path, required=True)
    parser.add_argument('--out', type=Path, default=ROOT / 'music' / 'out' / 'quiet_hours')
    parser.add_argument('--no-preview', action='store_true')
    args = parser.parse_args()
    if not args.soundfont.is_file():
        parser.error('soundfont does not exist')
    build(args.out.resolve(), args.soundfont.resolve(), not args.no_preview)
