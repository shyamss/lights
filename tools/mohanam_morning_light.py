#!/usr/bin/env python3
"""Render a gentle, original Carnatic Mohanam refrain over a Sa–Pa drone."""
import argparse
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from animations import mohanam_morning_light as visual
from tools.bhairavi_lamplight import build

# S R2 G3 P D2, in both directions. The first three notes recur as a refrain.
# The smaller passing pitch movements are slides into or out of those anchors.
PHRASES = (
    (0.85, "S R2 G3 P G3 R2 S", (
        (0, 0), (0.92, 0), (1.30, 2), (2.08, 2), (2.50, 4),
        (3.85, 4), (4.20, 7), (5.44, 7), (5.89, 4), (6.92, 4),
        (7.29, 2), (8.04, 2), (8.55, 0), (10.0, 0))),
    (12.80, "S R2 G3 R2 G3 P", (
        (0, 0), (0.92, 0), (1.30, 2), (2.08, 2), (2.50, 4),
        (3.80, 4), (4.38, 2), (5.18, 2), (5.67, 4),
        (6.85, 4), (7.32, 7), (10.2, 7))),
    (24.72, "G3 P D2 S' D2 P G3", (
        (0, 4), (1.06, 4), (1.45, 7), (2.76, 7), (3.21, 9),
        (4.22, 9), (4.70, 12), (6.20, 12), (6.69, 9), (7.62, 9),
        (8.01, 7), (8.93, 7), (9.50, 4), (10.55, 4))),
    (36.85, "S R2 G3 P D2 P G3 R2", (
        (0, 0), (0.92, 0), (1.30, 2), (2.08, 2), (2.50, 4),
        (3.85, 4), (4.24, 7), (5.29, 7), (5.74, 9), (6.66, 9),
        (7.13, 7), (7.92, 7), (8.38, 4), (9.14, 4), (9.58, 2), (10.4, 2))),
    (48.95, "P G3 R2 S", (
        (0, 7), (1.10, 7), (1.65, 4), (3.35, 4), (3.85, 2),
        (5.10, 2), (5.73, 0), (9.35, 0))),
)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=ROOT / "music" / "out")
    parser.add_argument("--preview-volume", type=float, default=1.0)
    args = parser.parse_args()
    build(args.out, args.preview_volume, animation=visual, phrases=PHRASES,
          section_names=("Refrain", "Opening petals", "Return"))
