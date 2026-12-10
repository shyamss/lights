#!/usr/bin/env python3
"""Build two light scores around specific CC BY-NC Saraga performances."""
import argparse
from dataclasses import dataclass
import hashlib
from pathlib import Path
import subprocess
import sys
import tempfile

import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from animations import malkauns_night_water, naattai_opening
from tools.loop_bundle import new_destination, write_bundle
from tools.music_build import RATE, load_bundle, preview

LICENSE = "https://creativecommons.org/licenses/by-nc/4.0/"
DATASET = "https://doi.org/10.5281/zenodo.4301737"


@dataclass(frozen=True)
class Excerpt:
    title: str
    recording: str
    credits: str
    mbid: str
    start: float
    end: float
    overlap: float


DESIGNS = {
    "naattai": (naattai_opening, Excerpt("Naattai Opening", "Ninne Bhajana",
        "V. Shankaranarayanan, M. R. Gopinath, Poovalur Srinivasan, Vaikom Gopalakrishnan",
        "e878a71a-8f1e-4fe0-8bdd-a64664328edd", 0.15, 42.75, 0.6)),
    "malkauns": (malkauns_night_water, Excerpt("Malkauns Night Water", "Raag Malkauns",
        "Satyasheel Deshpande", "52944bc0-4639-4760-be76-f2720a20be81", 59.0, 123.8, 0.8)),
}


def read_loop(source, excerpt):
    samples = round((excerpt.end - excerpt.start) * RATE)
    overlap = round(excerpt.overlap * RATE)
    pcm = subprocess.check_output([
        "ffmpeg", "-v", "error", "-ss", str(excerpt.start), "-i", str(source),
        "-t", str(samples / RATE), "-map", "0:a:0", "-ar", str(RATE),
        "-ac", "2", "-f", "f32le", "-",
    ])
    recording = np.frombuffer(pcm, dtype="<f4").reshape(-1, 2)
    if len(recording) != samples:
        raise ValueError("source does not cover the full excerpt")
    blend = np.linspace(0, 1, overlap, dtype=np.float32)[:, None]
    blend = blend * blend * (3 - 2 * blend)
    seam = recording[-overlap:] * (1 - blend) + recording[:overlap] * blend
    loop = np.concatenate((recording[overlap:-overlap], seam))
    loop *= min(0.29 / np.max(np.abs(loop)), 0.085 / np.sqrt(np.mean(loop ** 2)))
    return loop


def credit_preview(path, caption):
    with tempfile.TemporaryDirectory(dir=path.parent) as directory:
        folder = Path(directory)
        image = Image.new("RGBA", (1600, 100))
        draw = ImageDraw.Draw(image)
        font = ImageFont.load_default(size=23)
        for index, line in enumerate(caption.splitlines()[:3]):
            draw.text((800, 5 + 27 * index), line, font=font, fill="white", anchor="mt")
        image.save(folder / "credit.png")
        subprocess.run([
            "ffmpeg", "-v", "error", "-y", "-i", str(path.resolve()),
            "-i", "credit.png", "-filter_complex", "[0:v][1:v]overlay=0:H-h",
            "-map", "0:a:0",
            "-c:v", "libx264", "-crf", "20", "-preset", "fast", "-c:a", "copy",
            "-movflags", "+faststart", "credited.mp4",
        ], cwd=folder, check=True)
        (folder / "credited.mp4").replace(path)


def build(animation, excerpt, source, out):
    destination = new_destination(out, animation)
    track = read_loop(source, excerpt)
    length = len(track) // RATE
    source_url = f"https://musicbrainz.org/recording/{excerpt.mbid}"
    credit = (f"{excerpt.recording} | {excerpt.credits}\n"
              f"Saraga | CC BY-NC 4.0 | excerpted and crossfaded\n"
              f"{DATASET} | {LICENSE}")
    boundaries = [cue["start_s"] for cue in animation.LIGHT_SCORE] + [length]
    sections = [dict(name=cue["name"], start=boundaries[i] * RATE,
                     end=boundaries[i + 1] * RATE, bpm=40, instrument="silent", pitches=[60])
                for i, cue in enumerate(animation.LIGHT_SCORE)]
    write_bundle(
        destination, animation, track, title=excerpt.title, sections=sections,
        # The bundle requires a sample bank. The display plays with room input off.
        samples=[(dict(instrument="silent", pitch=60, file="silent.wav"), np.zeros((RATE // 10, 2)))],
        files={"ATTRIBUTION.md": credit + "\n" + source_url + "\n"},
        provenance=dict(recording=source_url, collection=DATASET, license=LICENSE,
                        performers=excerpt.credits, start_s=excerpt.start, end_s=excerpt.end,
                        crossfade_s=excerpt.overlap, input_sha256=hashlib.sha256(source.read_bytes()).hexdigest()))
    print(f"{excerpt.title}: {length}s, peak {np.max(np.abs(track)):.3f}, "
          f"RMS {np.sqrt(np.mean(track ** 2)):.3f}, seam {np.max(np.abs(track[0] - track[-1])):.5f}", flush=True)
    path = preview(load_bundle(destination), out, stimuli=[], volume=1.0)
    credit_preview(path, credit)
    print(path, flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("design", choices=DESIGNS)
    parser.add_argument("source", type=Path)
    parser.add_argument("--out", type=Path, default=ROOT / "music" / "out")
    args = parser.parse_args()
    build(*DESIGNS[args.design], args.source, args.out)
