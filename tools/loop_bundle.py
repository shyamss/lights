"""Package a seamless audio loop and its light score as a playable music bundle.

Shared by the builders for whole-second loops whose sound is computed in numpy or cut from a
licensed recording, rather than synthesized from a soundfont.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import sys
import tempfile
import zipfile

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from lightsd.sdk import SDK
from lightsd.validate import static_check
from tools.music_build import FPS, N, RATE, load_bundle, save_wav


def new_destination(out, animation):
    """Return the bundle directory, refusing to replace a finished one. Call before rendering audio."""
    destination = out / animation.META["name"]
    if destination.exists():
        raise FileExistsError(destination)
    out.mkdir(parents=True, exist_ok=True)
    return destination


def write_bundle(destination, animation, audio, *, title, sections, samples, files=None, **extra):
    """Render the lights, then write and validate the bundle directory and its zip.

    samples: list of (manifest entry, stereo pcm). files: {name: text} stored alongside the bundle.
    extra: additional manifest fields, such as score or provenance. Returns the rendered frames.
    """
    if len(audio) % RATE:
        raise ValueError("visual score expects a whole-second loop")
    code = (ROOT / "animations" / f"{destination.name}.py").read_text()
    report = static_check(code)
    if not report.ok:
        raise ValueError(report.errors)
    sdk = SDK(N)
    frames = np.array([animation.render(i / FPS, 1 / FPS, N, sdk, animation.PARAMS)
                       for i in range(len(audio) // RATE * FPS)])
    visual_score = dict(independent=True, cues=animation.LIGHT_SCORE)
    if hasattr(animation, "MUSICAL_CONTEXT"):
        visual_score["musical_context"] = animation.MUSICAL_CONTEXT
    visual_score["source_sha256"] = hashlib.sha256(code.encode()).hexdigest()
    manifest = dict(version=1, name=destination.name, title=title, sample_rate=RATE, fps=FPS, num_leds=N,
                    duration_samples=len(audio), audio="backdrop.wav", lights="lights.npy",
                    sections=sections, samples=[entry for entry, _ in samples], **extra,
                    visual_score=visual_score)
    with tempfile.TemporaryDirectory(dir=destination.parent) as tmp:
        stage = Path(tmp) / "bundle"
        stage.mkdir()
        save_wav(stage / "backdrop.wav", audio)
        for entry, pcm in samples:
            save_wav(stage / entry["file"], pcm)
        np.save(stage / "lights.npy", frames)
        (stage / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
        (stage / "light_score.py").write_text(code)
        for name, text in (files or {}).items():
            (stage / name).write_text(text)
        load_bundle(stage)
        stage.rename(destination)
    with zipfile.ZipFile(destination.with_suffix(".zip"), "w", zipfile.ZIP_DEFLATED) as archive:
        for file in sorted(destination.iterdir()):
            archive.write(file, file.name)
    return frames


def print_seams(audio, frames):
    print("Audio seam delta:", np.max(np.abs(audio[0] - audio[-1])),
          "Visual seam max step:", np.max(np.abs(frames[0].astype(int) - frames[-1])), flush=True)
