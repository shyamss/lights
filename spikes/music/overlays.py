"""Offline sample-overlay experiment. Run after score.py tidewater; no live mic input."""
from __future__ import annotations

import argparse
from bisect import bisect_right
from dataclasses import asdict, dataclass
import hashlib
import json
import math
from pathlib import Path
import shutil
import subprocess

import numpy as np
from scipy.io import wavfile

import score


@dataclass(frozen=True)
class Movement:
    start: float
    end: float
    bpm: float
    name: str
    instrument: str
    fx: tuple


def movements(track):
    starts = [t for t, _ in track.scenes]
    return [Movement(start, end, bpm, name, inst, tuple(fx[1:]))
            for start, end, bpm, name, inst, fx in zip(
                starts, starts[1:] + [track.end], [72, 104, 120, 66],
                ['Dawn', 'Current', 'Storm', 'Coda'],
                ['celesta', 'harp', 'celesta', 'piano'], track.fx)]


def quantize(t, sections):
    if not math.isfinite(t) or not 0 <= t < sections[-1].end:
        raise ValueError('stimulus outside score')
    section = sections[bisect_right([s.start for s in sections], t) - 1]
    eighth = 30 / section.bpm
    step = math.ceil((t - section.start) / eighth - 1e-10)
    return min(section.end, section.start + step * eighth)


def schedule(stimuli, sections, rate=score.SR, cooldown=0.18):
    events, last = [], -math.inf
    for i, t in enumerate(sorted(stimuli)):
        event = dict(stimulus_s=t, accepted=False)
        try:
            scheduled = quantize(t, sections)
        except ValueError:
            event['reason'] = 'outside score'
        else:
            if t - last < cooldown:
                event['reason'] = 'burst cooldown'
            elif scheduled >= sections[-1].end:
                event['reason'] = 'no grid point before score end'
            else:
                sample = math.ceil(scheduled * rate)
                section = sections[bisect_right([s.start for s in sections], scheduled + 1e-9) - 1]
                event.update(accepted=True, scheduled_sample=sample,
                             scheduled_s=sample / rate, wait_ms=(sample / rate - t) * 1000,
                             acknowledgement_frame=math.ceil(t * score.FPS),
                             note_frame=math.ceil(sample / rate * score.FPS),
                             movement=section.name, instrument=section.instrument,
                             pitch=[74, 77, 81][i % 3], velocity=[72, 84, 96][i % 3])
                last = t
        events.append(event)
    return events


def scripted_stimuli(sections):
    times = []
    for section in sections:
        # A burst, an isolated response, then several seconds of quiet.
        times.extend(section.start + d for d in (2.13, 2.17, 2.22, 2.41, 6.07, 13.31))
    times.extend([sections[1].start - 0.07, sections[2].start - 0.04,
                  sections[-1].end - 0.01, sections[-1].end + 0.2])
    return times


def place_samples(length, voices):
    out = np.zeros((length, 2), np.float32)
    for start, sample, gain in voices:
        if start < 0:
            raise ValueError('negative sample position')
        count = min(len(sample), length - start)
        if count > 0:
            out[start:start + count] += sample[:count] * gain
    return out


def common_gain(backdrop, overlay):
    mixed = backdrop + overlay
    peak = max(float(np.max(np.abs(x))) for x in (backdrop, overlay, mixed))
    gain = min(1.0, 0.95 / max(peak, 1e-9))
    return gain, mixed


def read_pcm(path):
    rate, data = wavfile.read(path)
    if rate != score.SR or data.ndim != 2 or data.shape[1] != 2 or data.dtype != np.int16:
        raise ValueError(f'{path}: expected stereo signed 16-bit PCM at {score.SR} Hz')
    return data.astype(np.float32) / 32768


def sample_bank(events, sections, directory, soundfont):
    directory.mkdir(parents=True, exist_ok=True)
    sf_hash = hashlib.sha256(soundfont.read_bytes()).hexdigest()
    renderer_hash = hashlib.sha256(Path(score.__file__).read_bytes()).hexdigest()
    bank, manifest = {}, []
    for event in events:
        if not event['accepted']:
            continue
        key = (event['movement'], event['instrument'], event['pitch'])
        if key in bank:
            continue
        section = next(s for s in sections if s.name == key[0])
        provenance = dict(movement=key[0], instrument=key[1], pitch=key[2],
                          fx=section.fx, soundfont_sha256=sf_hash, renderer_sha256=renderer_hash,
                          sample_rate=score.SR, duration_s=0.25, velocity=100,
                          fluidsynth_version=subprocess.check_output(
                              ['fluidsynth', '--version'], text=True).splitlines()[0])
        digest = hashlib.sha256(json.dumps(provenance, sort_keys=True).encode()).hexdigest()[:16]
        wav = directory / f'{key[0].lower()}_{key[1]}_{key[2]}_{digest}.wav'
        if not wav.exists():
            track = score.Track(notes=[score.Note(0, 0.25, key[2], 100, key[1])],
                                scenes=[(0, (0, 0, 0))], fx=[(0, *section.fx)])
            track.end = 0.25
            mid = wav.with_suffix('.mid')
            score.write_midi(track, mid)
            score.render_audio(track, mid, wav)
        bank[key] = read_pcm(wav)
        manifest.append(dict(file=wav.name, **provenance))
    (directory / 'manifest.json').write_text(json.dumps(manifest, indent=2) + '\n')
    return bank


def subtitle_time(t):
    ms = round(t * 1000)
    return f'{ms // 3600000:02}:{ms // 60000 % 60:02}:{ms // 1000 % 60:02},{ms % 1000:03}'


def write_captions(events, path):
    accepted = [e for e in events if e['accepted']]
    captions = []
    for i, event in enumerate(accepted):
        start = event['stimulus_s']
        end = min(start + 1.6, accepted[i + 1]['stimulus_s'] if i + 1 < len(accepted) else start + 1.6)
        line = (f"SIMULATED room event | {event['movement']}\n"
                f"{event['instrument']} MIDI {event['pitch']} at {event['scheduled_s']:.3f}s "
                f"(wait {event['wait_ms']:.0f} ms)")
        captions.append(f'{i + 1}\n{subtitle_time(start)} --> {subtitle_time(end)}\n{line}\n')
    path.write_text('\n'.join(captions))


def caption_encoder():
    # Some minimal ffmpeg builds can encode video but omit the libass subtitle filter.
    for binary in dict.fromkeys([shutil.which('ffmpeg'), '/usr/bin/ffmpeg']):
        if binary and Path(binary).is_file():
            filters = subprocess.check_output([binary, '-hide_banner', '-filters'],
                                              text=True, stderr=subprocess.DEVNULL)
            if any(line.split()[1:2] == ['subtitles'] for line in filters.splitlines()):
                return binary
    raise RuntimeError('captioned demo requires an ffmpeg build with the subtitles/libass filter')


def build(backdrop_path, output, soundfont):
    encoder = caption_encoder()
    output.mkdir(parents=True, exist_ok=True)
    score.SF2 = str(soundfont.resolve())
    track = score.tidewater()
    sections = movements(track)
    events = schedule(scripted_stimuli(sections), sections)
    backdrop = read_pcm(backdrop_path) * 0.6
    expected = int((track.end + 4) * score.SR)
    if len(backdrop) != expected:
        raise ValueError('backdrop length differs from current Tidewater score; regenerate it')
    bank = sample_bank(events, sections, output / 'samples', soundfont)
    voices = [(e['scheduled_sample'], bank[(e['movement'], e['instrument'], e['pitch'])],
               0.16 * e['velocity'] / 100) for e in events if e['accepted']]
    overlay = place_samples(len(backdrop), voices)
    gain, mixed = common_gain(backdrop, overlay)
    for name, audio in [('backdrop', backdrop), ('overlay_only', overlay), ('reactive', mixed)]:
        wavfile.write(output / f'{name}.wav', score.SR, (audio * gain * 32767).astype(np.int16))
    subprocess.run(['ffmpeg', '-loglevel', 'error', '-y', '-i', str(output / 'reactive.wav'),
                    '-b:a', '256k', str(output / 'reactive.mp3')], check=True)

    print('Rendering light gestures and immediate acknowledgements...', flush=True)
    overlay_track = score.Track(
        notes=[score.Note(e['scheduled_s'], 0.25, e['pitch'], e['velocity'], e['instrument'])
               for e in events if e['accepted']], scenes=[(0, (0, 0, 0))])
    overlay_track.end = track.end
    frames = score.render_lights(track)
    overlay_frames = score.render_lights(overlay_track)
    clipped_channels = 0
    for i, (base, over) in enumerate(zip(frames, overlay_frames)):
        combined = base.astype(np.uint16) + over
        clipped_channels += int(np.count_nonzero(combined > 255))
        frames[i] = np.clip(combined, 0, 255).astype(np.uint8)
    for event in events:
        if not event['accepted']:
            continue
        pixel = round(score.pos_of(event['pitch']))
        for age in range(6):
            frame = event['acknowledgement_frame'] + age
            if frame < len(frames):
                # One nearby neutral pixel distinguishes acknowledgement from the colored note.
                p = max(0, pixel - 2)
                frames[frame][p] = np.maximum(frames[frame][p], int(160 * (1 - age / 6)))
    score.timeline_png(frames, output / 'timeline.png')
    score.write_av(frames, output / 'reactive.wav', output / 'uncaptioned.mp4')
    write_captions(events, output / 'events.srt')
    subprocess.run([encoder, '-loglevel', 'error', '-y', '-i', 'uncaptioned.mp4',
                    '-vf', 'subtitles=events.srt', '-c:v', 'libx264', '-crf', '20',
                    '-c:a', 'copy', '-movflags', '+faststart', 'reactive.mp4'],
                   cwd=output, check=True)
    (output / 'uncaptioned.mp4').unlink()
    accepted = [e for e in events if e['accepted']]
    report = dict(simulated_input=True, sample_rate=score.SR, fps=score.FPS,
                  backdrop_source=str(backdrop_path.resolve()),
                  backdrop_sha256=hashlib.sha256(backdrop_path.read_bytes()).hexdigest(),
                  backdrop_gain=0.6, overlay_gain_at_velocity_100=0.16, common_gain=gain,
                  mixed_peak=float(np.max(np.abs(mixed))) * gain,
                  accepted=len(accepted), rejected=len(events) - len(accepted),
                  max_wait_ms=max(e['wait_ms'] for e in accepted),
                  saturated_light_channels_before_ack=clipped_channels,
                  movements=[asdict(s) for s in sections], events=events)
    (output / 'events.json').write_text(json.dumps(report, indent=2) + '\n')
    print(f"Demo: {output / 'reactive.mp4'}; {len(accepted)} accepted stimuli", flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--backdrop', type=Path, default=score.OUT / 'tidewater.wav')
    parser.add_argument('--out', type=Path, default=score.OUT / 'reactive')
    parser.add_argument('--soundfont', type=Path, default=Path(score.SF2))
    args = parser.parse_args()
    if not args.backdrop.is_file():
        parser.error('backdrop missing; run .venv/bin/python spikes/music/score.py tidewater first')
    if not args.soundfont.is_file():
        parser.error('soundfont missing; pass --soundfont PATH')
    build(args.backdrop.resolve(), args.out.resolve(), args.soundfont.resolve())
