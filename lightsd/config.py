"""lightsd configuration: defaults, overridable by a JSON file."""
from __future__ import annotations

import json
import math
import os
import secrets
from dataclasses import asdict, dataclass, field, fields
from pathlib import Path

from . import NUM_LEDS


@dataclass
class Config:
    serial_port: str | None = "/dev/ttyUSB0"   # None = no hardware (simulation)
    baud: int = 921600
    num_leds: int = NUM_LEDS
    branches: list = field(default_factory=list)
    fps: float = 60.0
    api_host: str = "0.0.0.0"
    api_port: int = 8080
    data_dir: str = str(Path.home() / "lights")
    token_file: str = str(Path.home() / ".config" / "lightsd" / "token")
    default_animation: str = "rainbow"
    crossfade_s: float = 0.6
    max_strikes: int = 3
    render_timeout_s: float = 0.25
    gallery: dict = field(default_factory=dict)  # optional outbound playlist sync: url, token_file
    audio: dict = field(default_factory=lambda: {
        "enabled": True,
        "device": None,        # substring of the ALSA/PyAudio device name; None = first input device
        "rate": 44100,
        "synthetic": False,    # True = fake 120 BPM music (testing without a mic)
        "gate": None,          # RMS treated as silence (None = 1e-4); raise for a hissy mic, e.g. 0.015
        "output": None,        # playback device substring for file audio; None = system default
    })

    @property
    def layout(self):
        from .layout import Layout
        return Layout(self.num_leds,self.branches,require_pins=True)

    @property
    def animations_dir(self) -> Path:
        return Path(self.data_dir) / "animations"

    @property
    def media_dir(self) -> Path:
        return Path(self.data_dir) / "media"

    @property
    def music_dir(self) -> Path:
        return Path(self.data_dir) / "music"

    @property
    def state_file(self) -> Path:
        return Path(self.data_dir) / "state.json"

    @classmethod
    def load(cls, path: str | None) -> "Config":
        cfg = cls()
        if path and Path(path).exists():
            data = json.loads(Path(path).read_text())
            if not isinstance(data, dict):
                raise ValueError('configuration must contain an object')
            allowed = {f.name for f in fields(cls)}
            for k, v in data.items():
                if k == "audio" and isinstance(v, dict):
                    cfg.audio.update(v)
                elif k in allowed:
                    setattr(cfg, k, v)
            if data.get('branches') and 'num_leds' not in data:
                from .layout import Layout
                cfg.num_leds=Layout(branches=data['branches'],require_pins=True).n
        cfg.validate()
        return cfg

    def validate(self):
        """Reject invalid loop/device settings before starting any worker threads."""
        for name in ('fps', 'render_timeout_s'):
            value = getattr(self, name)
            if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or value <= 0:
                raise ValueError(f'invalid {name}')
        if (isinstance(self.crossfade_s, bool) or not isinstance(self.crossfade_s, (int, float))
                or not math.isfinite(self.crossfade_s) or self.crossfade_s < 0):
            raise ValueError('invalid crossfade_s')
        for name in ('baud', 'max_strikes'):
            value = getattr(self, name)
            if type(value) is not int or value <= 0:
                raise ValueError(f'invalid {name}')
        if type(self.api_port) is not int or not 1 <= self.api_port <= 65535:
            raise ValueError('invalid api_port')
        if not isinstance(self.audio, dict) or not isinstance(self.gallery, dict):
            raise ValueError('audio and gallery configuration must be objects')
        if self.serial_port is not None and (not isinstance(self.serial_port, str) or not self.serial_port):
            raise ValueError('invalid serial_port')
        self.layout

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
