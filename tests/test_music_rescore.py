import hashlib
import json
from pathlib import Path
import subprocess
import sys

import numpy as np

from lightsd.music.bundle import load_bundle
from .test_music import make_bundle

ROOT = Path(__file__).resolve().parents[1]

ANIMATION = '''META = {"name": "new_visual", "description": "An independent drifting light", "audio": False}
PARAMS = {}
MUSICAL_CONTEXT = {"bpm": 60, "duration": 2.0}
LIGHT_SCORE = [{"scene": "drift", "start": 0.0, "end": 2.0, "phase": 0.5, "pulse": 1.0}]
def render(t, dt, n, sdk, params):
    out = sdk.np.zeros((n, 3), dtype=sdk.np.uint8)
    out[int(t * 25) % n] = (17, 88, 33)
    return out
'''


def run_rescore(source, animation, destination):
    return subprocess.run([sys.executable, str(ROOT / 'tools/music_rescore.py'),
                           '--bundle', str(source), '--animation', str(animation),
                           '--out', str(destination), '--no-preview'],
                          cwd=ROOT, text=True, capture_output=True, timeout=60)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def test_new_visual_score_preserves_audio_and_samples(tmp_path):
    source = make_bundle(tmp_path / 'original')
    meta=json.loads((source/'manifest.json').read_text())
    meta['title']='Approved musical title'
    (source/'manifest.json').write_text(json.dumps(meta))
    original_hashes = {p.name: digest(p) for p in source.glob('*.wav')}
    animation = tmp_path / 'new_visual.py'
    animation.write_text(ANIMATION+'\nCOLOR_VARIATION = {"period_s": 11, "blend_s": 5, "hue_range": 0.065, "spatial_depth": 0.28}\n')
    destination = tmp_path / 'new_visual'
    result = run_rescore(source, animation, destination)
    assert result.returncode == 0, result.stdout + result.stderr
    assert original_hashes == {name: digest(destination / name) for name in original_hashes}
    assert original_hashes == {p.name: digest(p) for p in source.glob('*.wav')}
    output = load_bundle(destination)
    assert output.name == 'new_visual'
    assert output.manifest['title']=='Approved musical title'
    assert output.manifest['visual_score']['independent'] is True
    assert output.manifest['visual_score']['cues'][0]['phase'] == 0.5
    assert output.manifest['color_variation']['hue_range'] == .065
    assert output.manifest['sections'] == json.loads((source / 'manifest.json').read_text())['sections']
    assert not np.array_equal(output.lights[0], output.lights[60])
    assert (destination.with_suffix('.zip')).is_file()
    again = run_rescore(source, animation, destination)
    assert again.returncode != 0
    assert original_hashes == {name: digest(destination / name) for name in original_hashes}


def test_rescore_rejects_unsafe_animation_before_publishing(tmp_path):
    source = make_bundle(tmp_path / 'original')
    animation = tmp_path / 'unsafe.py'
    animation.write_text(ANIMATION + '\nopen("/tmp/not_allowed", "w")\n')
    destination = tmp_path / 'new_visual'
    result = run_rescore(source, animation, destination)
    assert result.returncode != 0
    assert not destination.exists()
