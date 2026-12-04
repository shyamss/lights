import json
import struct
import wave
from pathlib import Path

import numpy as np
import pytest

from lightsd.music.bundle import load_bundle

SAMPLE_RATE = 48000
FPS = 60
NUM_LEDS = 8
DURATION = 480
FRAMES = 1


def _write_wav(path, n_frames=DURATION, channels=2):
    path = Path(path)
    with wave.open(str(path), 'wb') as w:
        w.setnchannels(channels)
        w.setsampwidth(2)
        w.setframerate(SAMPLE_RATE)
        frames = bytearray()
        for i in range(n_frames):
            left = int(10000 * np.sin(i / 10.0))
            right = int(-8000 * np.cos(i / 12.0))
            if channels == 2:
                frames += struct.pack('<hh', left, right)
            else:
                frames += struct.pack('<h', left)
        w.writeframes(bytes(frames))


def _write_bundle(root, *, duration=DURATION, channels=2, audio_name='backdrop.wav'):
    root = Path(root)
    root.mkdir(parents=True, exist_ok=True)
    _write_wav(root / audio_name, channels=channels)
    lights = np.zeros((FRAMES, NUM_LEDS, 3), dtype=np.uint8)
    lights[:, :, 0] = np.arange(FRAMES, dtype=np.uint8)[:, None] * 10
    np.save(root / 'lights.npy', lights)
    manifest = {
        'version': 1,
        'name': 'test_bundle',
        'sample_rate': SAMPLE_RATE,
        'fps': FPS,
        'num_leds': NUM_LEDS,
        'duration_samples': duration,
        'audio': audio_name,
        'lights': 'lights.npy',
        'sections': [
            {'start': 0, 'end': DURATION // 2, 'bpm': 120.0, 'instrument': 'pad',
             'pitches': [60, 64]},
            {'start': DURATION // 2, 'end': DURATION, 'bpm': 140.0, 'instrument': 'bass',
             'pitches': [48]},
        ],
        'samples': [
            {'id': 's1', 'file': 'sample.wav', 'instrument': 'pad', 'pitch': 60},
            {'id': 's2', 'file': 'sample.wav', 'instrument': 'pad', 'pitch': 64},
            {'id': 's3', 'file': 'sample.wav', 'instrument': 'bass', 'pitch': 48},
        ],
    }
    (root / 'sample.wav').write_bytes((root / audio_name).read_bytes())
    (root / 'manifest.json').write_text(json.dumps(manifest))
    return root


def test_valid_load(tmp_path):
    root = _write_bundle(tmp_path / 'bundle')
    b = load_bundle(root)
    assert b.name == 'test_bundle'
    assert b.rate == SAMPLE_RATE
    assert b.fps == FPS
    assert isinstance(b.audio, np.ndarray)
    assert b.audio.shape == (DURATION, 2)
    assert b.audio.dtype == np.float32
    assert np.isfinite(b.audio).all()
    assert b.lights.shape == (FRAMES, NUM_LEDS, 3)
    assert b.lights.dtype == np.uint8
    assert isinstance(b.sections, list) and len(b.sections) == 2
    assert b.samples[('pad', 60)].shape == (DURATION, 2)


def test_traversal_rejected(tmp_path):
    root = _write_bundle(tmp_path / 'bundle')
    outside = tmp_path / 'outside.wav'
    outside.write_bytes((root / 'backdrop.wav').read_bytes())
    manifest = json.loads((root / 'manifest.json').read_text())
    manifest['audio'] = '../outside.wav'
    (root / 'manifest.json').write_text(json.dumps(manifest))
    with pytest.raises(ValueError, match='asset path'):
        load_bundle(root)


def test_nan_bpm_rejected(tmp_path):
    root = _write_bundle(tmp_path / 'bundle')
    text = (root / 'manifest.json').read_text()
    text = text.replace('"bpm": 120.0', '"bpm": NaN')
    assert 'NaN' in text
    (root / 'manifest.json').write_text(text)
    with pytest.raises(ValueError, match='bpm'):
        load_bundle(root)


def test_non_stereo_audio_rejected(tmp_path):
    root = _write_bundle(tmp_path / 'bundle', channels=1)
    with pytest.raises(ValueError, match='stereo'):
        load_bundle(root)


def test_duration_mismatch_rejected(tmp_path):
    root = _write_bundle(tmp_path / 'bundle', duration=DURATION + 100)
    with pytest.raises(ValueError, match='duration'):
        load_bundle(root)


def test_symlink_escape_rejected(tmp_path):
    root = _write_bundle(tmp_path / 'bundle')
    outside = tmp_path / 'secret.npy'
    np.save(outside, np.zeros((FRAMES, NUM_LEDS, 3), dtype=np.uint8))
    (root / 'lights.npy').unlink()
    (root / 'lights.npy').symlink_to(outside)
    with pytest.raises(ValueError, match='symlinks'):
        load_bundle(root)
