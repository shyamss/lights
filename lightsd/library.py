"""On-disk store of animation modules: <animations_dir>/<name>.py"""
from __future__ import annotations

import os
import re
from pathlib import Path

from .validate import static_check

NAME_RE = re.compile(r"^[a-z][a-z0-9_]{0,39}$")


def check_name(name: str) -> str:
    if not isinstance(name, str) or not NAME_RE.fullmatch(name):
        raise ValueError("animation name must be 1-40 chars: lowercase letters, digits, underscore; "
                         "starting with a letter")
    return name


class Library:
    def __init__(self, root: Path):
        self.root = Path(root)
        self.root.mkdir(parents=True, exist_ok=True)

    def path(self, name: str) -> Path:
        return self.root / f"{check_name(name)}.py"

    def exists(self, name: str) -> bool:
        return self.path(name).exists()

    def get(self, name: str) -> str:
        p = self.path(name)
        if not p.exists():
            raise KeyError(name)
        return p.read_text()

    def save(self, name: str, code: str):
        p = self.path(name)
        tmp = p.with_suffix(".tmp")
        tmp.write_text(code)
        os.replace(tmp, p)  # atomic

    def delete(self, name: str):
        p = self.path(name)
        if not p.exists():
            raise KeyError(name)
        p.unlink()

    def list(self) -> list[dict]:
        out = []
        for p in sorted(self.root.glob("*.py")):
            if not NAME_RE.match(p.stem):
                continue
            rep = static_check(p.read_text())
            out.append({
                "name": p.stem,
                "description": rep.meta.get("description", ""),
                "audio": bool(rep.meta.get("audio", False)),
                "params": rep.params,
                "valid": rep.ok,
            })
        return out
