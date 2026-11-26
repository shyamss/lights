"""lightsd configuration: defaults, overridable by a JSON file."""
from __future__ import annotations

import json
import os
import secrets
from dataclasses import asdict, dataclass, field
from pathlib import Path

from . import NUM_LEDS


@dataclass
class Config:
    serial_port: str | None = "/dev/ttyUSB0"   # None = no hardware (simulation)
    baud: int = 921600
    num_leds: int = NUM_LEDS
    fps: float = 60.0
    api_host: str = "0.0.0.0"
    api_port: int = 8080
    data_dir: str = str(Path.home() / "lights")
    token_file: str = str(Path.home() / ".config" / "lightsd" / "token")
    default_animation: str = "rainbow"
    crossfade_s: float = 0.6
    max_strikes: int = 3
    render_timeout_s: float = 0.25
    audio: dict = field(default_factory=lambda: {
        "enabled": True,
        "device": None,        # substring of the ALSA/PyAudio device name; None = first input device
        "rate": 44100,
        "synthetic": False,    # True = fake 120 BPM music (testing without a mic)
        "gate": None,          # RMS treated as silence (None = 1e-4); raise for a hissy mic, e.g. 0.015
        "output": None,        # playback device substring for file audio; None = system default
    })

    @property
    def animations_dir(self) -> Path:
        return Path(self.data_dir) / "animations"

    @property
    def media_dir(self) -> Path:
        return Path(self.data_dir) / "media"

    @property
    def state_file(self) -> Path:
        return Path(self.data_dir) / "state.json"

    @classmethod
    def load(cls, path: str | None) -> "Config":
        cfg = cls()
        if path and Path(path).exists():
            data = json.loads(Path(path).read_text())
            for k, v in data.items():
                if k == "audio" and isinstance(v, dict):
                    cfg.audio.update(v)
                elif hasattr(cfg, k):
                    setattr(cfg, k, v)
        return cfg

    def to_dict(self) -> dict:
        return asdict(self)


def load_or_create_token(path: str) -> str:
    p = Path(path)
    if p.exists():
        return p.read_text().strip()
    p.parent.mkdir(parents=True, exist_ok=True)
    token = secrets.token_urlsafe(24)
    old = os.umask(0o077)
    try:
        p.write_text(token + "\n")
    finally:
        os.umask(old)
    os.chmod(p, 0o600)
    return token
