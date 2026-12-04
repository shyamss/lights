#!/usr/bin/env python3
"""Pair an independent visual score with approved audio, without resynthesizing it."""
from __future__ import annotations

import argparse
import ast
import hashlib
import json
import math
import os
from pathlib import Path
import shutil
import sys
import tempfile
import zipfile

# Spawned sandbox processes import this entry point before their worker setup.
for thread_variable in ('OPENBLAS_NUM_THREADS', 'OMP_NUM_THREADS', 'MKL_NUM_THREADS'):
    os.environ[thread_variable] = '1'

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from lightsd.library import check_name
from lightsd.layout import Layout
from lightsd.music.bundle import load_bundle
from lightsd.sandbox import AnimationError, Sandbox
from lightsd.sdk import AudioFeatures
from lightsd.validate import static_check


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def literal_metadata(code):
    metadata = {}
    for node in ast.parse(code).body:
        if isinstance(node, ast.Assign):
            for target in node.targets:
                if isinstance(target, ast.Name) and target.id in ('MUSICAL_CONTEXT', 'LIGHT_SCORE', 'COLOR_VARIATION'):
                    try:
                        metadata[target.id] = ast.literal_eval(node.value)
                    except (ValueError, TypeError) as exc:
                        raise ValueError(f'{target.id} must be a plain literal') from exc
    return metadata


def rescore(source, animation, destination, make_preview=True, preview_volume=0.75, layout=None):
    source, animation, destination = Path(source), Path(animation), Path(destination)
    check_name(destination.name)
    if destination.exists():
        raise ValueError('output bundle exists; choose a new name')
    bundle = load_bundle(source)
    code = animation.read_text()
    report = static_check(code)
    if not report.ok:
        raise ValueError('animation rejected: ' + '; '.join(report.errors))
    if report.meta.get('name') != destination.name:
        raise ValueError('animation META.name must match the new bundle name')
    if not math.isfinite(preview_volume) or not 0 <= preview_volume <= 1:
        raise ValueError('preview volume must be between 0 and 1')
    metadata = literal_metadata(code)
    try:
        json.dumps(metadata, allow_nan=False)
    except (TypeError, ValueError) as exc:
        raise ValueError('visual score metadata must be finite JSON data') from exc
    audio_files = {bundle.manifest['audio'], *(s['file'] for s in bundle.manifest['samples'])}
    hashes = {name: digest(source / name) for name in sorted(audio_files)}
    duration = bundle.manifest['duration_samples']
    count = math.ceil(duration * bundle.fps / bundle.rate)
    target_layout = layout or Layout(bundle.lights.shape[1],bundle.manifest.get('branches'))
    n = target_layout.n
    destination.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=destination.parent, prefix='.rescore-') as tmp:
        stage = Path(tmp) / 'bundle'
        shutil.copytree(source, stage)
        box = Sandbox(n,target_layout.logical_spec())
        try:
            _, params = box.load(code, destination.name)
            frames = np.lib.format.open_memmap(stage / bundle.manifest['lights'], mode='w+',
                                               dtype=np.uint8, shape=(count, n, 3))
            audio = AudioFeatures().to_dict()
            for i in range(count):
                rgb, _ = box.render(i / bundle.fps, 1 / bundle.fps, i, params, audio, timeout=0.25)
                frames[i] = np.frombuffer(rgb, np.uint8).reshape(n, 3)
            frames.flush()
            del frames
        finally:
            box.close()
        (stage / 'light_score.py').write_text(code)
        manifest = dict(bundle.manifest)
        manifest['num_leds'] = n
        if layout is not None or 'branches' in manifest:
            manifest['branches'] = target_layout.logical_spec()
        manifest.update(name=destination.name, title=report.meta.get('title') or
                        bundle.manifest.get('title') or destination.name.replace('_', ' ').title())
        if 'COLOR_VARIATION' in metadata:
            manifest['color_variation'] = metadata['COLOR_VARIATION']
        manifest['visual_score'] = {
            'independent': True, 'source_sha256': hashlib.sha256(code.encode()).hexdigest(),
            'source_bundle': bundle.name, 'source_audio_sha256': hashes[bundle.manifest['audio']],
            'unchanged_audio_assets': hashes,
            'cues': metadata.get('LIGHT_SCORE', []),
            'musical_context': metadata.get('MUSICAL_CONTEXT', {}),
        }
        (stage / 'manifest.json').write_text(json.dumps(manifest, indent=2) + '\n')
        validated = load_bundle(stage)
        del validated
        for name, expected in hashes.items():
            if digest(stage / name) != expected:
                raise ValueError(f'audio asset changed unexpectedly: {name}')
        stage.rename(destination)
    archive = destination.with_suffix('.zip')
    with zipfile.ZipFile(archive, 'w', zipfile.ZIP_DEFLATED) as output:
        for path in sorted(destination.rglob('*')):
            if path.is_file():
                output.write(path, path.relative_to(destination))
    result = dict(name=destination.name, frames=count, duration_s=duration / bundle.rate,
                  unchanged_audio_assets=hashes, archive=str(archive), archive_bytes=archive.stat().st_size)
    print(json.dumps(result, indent=2), flush=True)
    if make_preview:
        from tools.music_build import preview
        print(preview(load_bundle(destination), destination.parent, stimuli=[], volume=preview_volume), flush=True)
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--bundle', type=Path, required=True)
    parser.add_argument('--animation', type=Path, required=True)
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--no-preview', action='store_true')
    parser.add_argument('--preview-volume', type=float, default=0.75)
    parser.add_argument('--layout',type=Path,help='render named branches from a layout JSON file')
    args = parser.parse_args()
    try:
        rescore(args.bundle.resolve(), args.animation.resolve(), args.out.resolve(),
                not args.no_preview, args.preview_volume,
                Layout.from_file(args.layout) if args.layout else None)
    except (ValueError, OSError, AnimationError) as exc:
        parser.exit(1, f'music rescore: {exc}\n')
