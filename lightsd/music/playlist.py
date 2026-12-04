"""Persistent playlist selection; playback stays on the controller."""
from __future__ import annotations

import random

from ..library import check_name


class Playlist:
    def __init__(self, state=None):
        self.entries = []
        self.mode = 'sequence'
        self.enabled = False
        self.index = -1
        self.error = None
        if state:
            self.update(state)
            index = state.get('index', -1)
            if type(index) is int and -1 <= index < len(self.entries):
                self.index = index

    def update(self, updates):
        if not isinstance(updates, dict) or set(updates) - {'entries', 'mode', 'enabled', 'index', 'error'}:
            raise ValueError('playlist controls: entries, mode, enabled')
        entries = updates.get('entries', self.entries)
        mode = updates.get('mode', self.mode)
        enabled = updates.get('enabled', self.enabled)
        if not isinstance(entries, list) or len(entries) > 128:
            raise ValueError('playlist must contain at most 128 songs')
        if any(not isinstance(name, str) for name in entries):
            raise ValueError('playlist song names must be strings')
        entries = [check_name(name) for name in entries]
        if len(set(entries)) != len(entries):
            raise ValueError('playlist songs must be unique')
        if mode not in ('sequence', 'shuffle'):
            raise ValueError('playlist mode must be sequence or shuffle')
        if type(enabled) is not bool:
            raise ValueError('playlist enabled must be a boolean')
        if enabled and not entries:
            raise ValueError('add a song before starting the playlist')
        current = self.entries[self.index] if 0 <= self.index < len(self.entries) else None
        if current in entries:
            self.index = entries.index(current)
        elif self.entries != entries:
            # Finish a removed current song; its successor takes its former place.
            self.index = max(-1, min(self.index - 1, len(entries) - 1))
        self.entries, self.mode, self.enabled = list(entries), mode, enabled
        self.error = None

    def next_index(self):
        if not self.entries:
            raise ValueError('playlist is empty')
        if self.mode == 'shuffle' and len(self.entries) > 1:
            return random.choice([i for i in range(len(self.entries)) if i != self.index])
        return (self.index + 1) % len(self.entries)

    def status(self):
        return dict(entries=list(self.entries), mode=self.mode, enabled=self.enabled,
                    index=self.index, error=self.error)
