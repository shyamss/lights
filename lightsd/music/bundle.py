"""Validated data-only music bundles; no animation code is loaded here."""
from __future__ import annotations

from dataclasses import dataclass
import io
import json
import math
from pathlib import Path
import tempfile
import wave
import zipfile

import numpy as np

from ..library import check_name

MAX_BYTES = 160 * 1024 * 1024
RATE, FPS = 48000, 60


def integer(value, low, high, label):
    if type(value) is not int or not low <= value <= high:
        raise ValueError(f'invalid {label}')
    return value


def number(value, low, high, label):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f'invalid {label}')
    if not math.isfinite(value) or not low <= value <= high:
        raise ValueError(f'invalid {label}')
    return float(value)


def asset(root, name):
    if not isinstance(name, str) or not name or Path(name).is_absolute() or '..' in Path(name).parts:
        raise ValueError('invalid asset path')
    path = root / name
    if any(p.is_symlink() for p in [path, *path.parents] if p != root.parent):
        raise ValueError('symlinks are not allowed in bundles')
    if not path.resolve().is_relative_to(root.resolve()) or not path.is_file():
        raise ValueError(f'missing or unsafe asset: {name}')
    if path.stat().st_size > MAX_BYTES:
        raise ValueError('asset too large')
    return path


def read_wav(path, limit):
    try:
        with wave.open(str(path), 'rb') as wav:
            if (wav.getframerate(), wav.getnchannels(), wav.getsampwidth(), wav.getcomptype()) != (RATE, 2, 2, 'NONE'):
                raise ValueError('audio must be stereo 16-bit PCM at 48000 Hz')
            frames = wav.getnframes()
            if not 0 < frames <= limit:
                raise ValueError('invalid audio duration')
            data = wav.readframes(frames)
            if len(data) != frames * 4:
                raise ValueError('truncated audio')
        return np.frombuffer(data, '<i2').reshape(-1, 2).astype(np.float32) / 32768
    except (wave.Error, EOFError) as exc:
        raise ValueError(f'invalid WAV: {exc}') from exc


@dataclass
class Bundle:
    name: str
    rate: int
    fps: int
    audio: np.ndarray
    lights: np.ndarray
    sections: list[dict]
    samples: dict
    manifest: dict


def load_bundle(path):
    root = Path(path)
    try:
        if asset(root, 'manifest.json').stat().st_size > 128 * 1024:
            raise ValueError('manifest too large')
        meta = json.loads((root / 'manifest.json').read_text())
        if not isinstance(meta, dict) or type(meta.get('version')) is not int or meta['version'] != 1:
            raise ValueError('unsupported bundle version')
        if 'color_variation' in meta:
            from .color import validate_policy
            validate_policy(meta['color_variation'])
        name = check_name(meta['name'])
        rate = integer(meta['sample_rate'], RATE, RATE, 'sample rate')
        fps = integer(meta['fps'], FPS, FPS, 'frame rate')
        n = integer(meta['num_leds'], 1, 1000, 'pixel count')
        if 'branches' in meta:
            from ..layout import Layout
            if not isinstance(meta['branches'],list) or not meta['branches'] or any(
                    not isinstance(b,dict) or set(b)!={'name','count'} for b in meta['branches']):
                raise ValueError('bundle branches require only name and count')
            Layout(n,meta['branches'])
        duration = integer(meta['duration_samples'], 1, RATE * 300, 'duration')
        audio = read_wav(asset(root, meta['audio']), RATE * 300)
        if len(audio) != duration:
            raise ValueError('audio duration does not match manifest')
        lights = np.load(asset(root, meta['lights']), mmap_mode='r', allow_pickle=False)
        if not isinstance(lights, np.ndarray):
            if hasattr(lights, 'close'):
                lights.close()
            raise ValueError('lights must be a single NPY array')
        frames = math.ceil(duration * fps / rate)
        if lights.dtype != np.uint8 or lights.shape != (frames, n, 3):
            raise ValueError('light frame shape/dtype does not match score')
        sections = meta['sections']
        if not isinstance(sections, list) or not 1 <= len(sections) <= 128:
            raise ValueError('invalid sections')
        end = 0
        for section in sections:
            if not isinstance(section, dict):
                raise ValueError('invalid section')
            start = integer(section['start'], 0, duration - 1, 'section start')
            stop = integer(section['end'], start + 1, duration, 'section end')
            if start != end:
                raise ValueError('sections must cover the timeline without gaps')
            number(section['bpm'], 40, 180, 'bpm')
            if not isinstance(section['instrument'], str) or not section['instrument']:
                raise ValueError('invalid instrument')
            pitches = section['pitches']
            if not isinstance(pitches, list) or not 1 <= len(pitches) <= 12:
                raise ValueError('invalid overlay vocabulary')
            for pitch in pitches:
                integer(pitch, 0, 127, 'pitch')
            end = stop
        if end != duration:
            raise ValueError('sections must cover the audio tail')
        entries, samples, sample_bytes = meta['samples'], {}, 0
        if not isinstance(entries, list) or not 1 <= len(entries) <= 64:
            raise ValueError('invalid sample bank')
        for item in entries:
            key = (item['instrument'], integer(item['pitch'], 0, 127, 'sample pitch'))
            if key in samples:
                raise ValueError('duplicate sample')
            sample = read_wav(asset(root, item['file']), RATE * 6)
            sample_bytes += sample.nbytes
            if sample_bytes > 64 * 1024 * 1024:
                raise ValueError('sample bank too large')
            samples[key] = sample
        if any((s['instrument'], p) not in samples for s in sections for p in s['pitches']):
            raise ValueError('overlay vocabulary missing from sample bank')
        return Bundle(name, rate, fps, audio, lights, sections, samples, meta)
    except (KeyError, TypeError, OSError, EOFError, json.JSONDecodeError, UnicodeError) as exc:
        raise ValueError(f'invalid music bundle: {exc}') from exc


def install_bundle(directory, name, data):
    check_name(name)
    if not data or len(data) > MAX_BYTES:
        raise ValueError('bundle upload must be between 1 byte and 160 MiB')
    root = Path(directory)
    root.mkdir(parents=True, exist_ok=True)
    if (root / name).exists():
        raise FileExistsError('bundle already exists; use a new name for a revised score')
    with tempfile.TemporaryDirectory(dir=root, prefix='.upload-') as tmp:
        stage = Path(tmp) / 'bundle'
        stage.mkdir()
        try:
            with zipfile.ZipFile(io.BytesIO(data)) as archive:
                entries = archive.infolist()
                if len(entries) > 256 or sum(e.file_size for e in entries) > MAX_BYTES:
                    raise ValueError('expanded bundle too large')
                seen = set()
                for entry in entries:
                    p = Path(entry.filename)
                    if (p.is_absolute() or '..' in p.parts or '\\' in entry.filename
                            or (entry.external_attr >> 16) & 0o170000 == 0o120000
                            or entry.filename in seen):
                        raise ValueError('unsafe archive entry')
                    seen.add(entry.filename)
                    if entry.is_dir():
                        continue
                    target = stage / p
                    target.parent.mkdir(parents=True, exist_ok=True)
                    target.write_bytes(archive.read(entry))
            bundle = load_bundle(stage)
            if bundle.name != name:
                raise ValueError('bundle name does not match upload name')
            del bundle
            stage.rename(root / name)
        except (zipfile.BadZipFile, RuntimeError, NotImplementedError) as exc:
            raise ValueError('invalid ZIP bundle') from exc
    return {'saved': name, 'bytes': len(data)}
