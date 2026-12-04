"""Device-independent sample clock, bounded mixer, and light-score playback."""
from __future__ import annotations

from collections import deque
import math
import secrets
import threading

import numpy as np

from .bundle import number
from .color import vary_colors


class Transport:
    MAX_VOICES = 6

    def __init__(self, bundle, volume=0.25, loop=True):
        self.bundle, self.loop = bundle, loop
        self.lock = threading.RLock()
        self.cursor = 0
        self.paused = False
        self.finished = False
        self.volume = number(volume, 0, 1, 'volume')
        self._gain = 0.0
        self._last_output = np.zeros(2, np.float32)
        self.voices = []
        self.events = deque(maxlen=32)
        self.accepted = self.rejected = self.clipped_samples = 0
        self._last_trigger = -bundle.rate
        self.color_seed = secrets.randbits(32)
        self.color_policy = bundle.manifest.get('color_variation')

    def section(self, position):
        local = position % len(self.bundle.audio)
        return next(s for s in self.bundle.sections if s['start'] <= local < s['end'])

    def trigger(self, strength=0.5, visible_position=None):
        strength = number(strength, 0, 1, 'strength')
        with self.lock:
            if self.paused or self.finished or self.cursor - self._last_trigger < self.bundle.rate * 0.6:
                self.rejected += 1
                return {'accepted': False, 'reason': 'paused, finished, or cooldown'}
            self.voices = [v for v in self.voices if v['start'] + len(v['sample']) > self.cursor]
            if len(self.voices) >= self.MAX_VOICES:
                self.rejected += 1
                return {'accepted': False, 'reason': 'voice limit'}
            duration, rate = len(self.bundle.audio), self.bundle.rate
            # The callback has already submitted everything before cursor to the device.
            local = self.cursor % duration
            section = self.section(self.cursor)
            grid = rate * 30 / section['bpm']
            target = min(section['end'], section['start'] + math.ceil(
                (local + 1 - section['start']) / grid) * grid)
            start = self.cursor - local + math.ceil(target)
            if not self.loop and start >= duration:
                self.rejected += 1
                return {'accepted': False, 'reason': 'score ending'}
            section = self.section(start)
            pitch = section['pitches'][self.accepted % len(section['pitches'])]
            event = dict(start=start, acknowledgement=self.cursor if visible_position is None else visible_position,
                         pitch=pitch, instrument=section['instrument'], strength=strength)
            self.voices.append({**event, 'sample': self.bundle.samples[(section['instrument'], pitch)]})
            self.events.append(event)
            self._last_trigger = self.cursor
            self.accepted += 1
            return {'accepted': True, 'scheduled_sample': start, 'pitch': pitch,
                    'instrument': section['instrument']}

    def mix(self, count):
        with self.lock:
            rate, duration = self.bundle.rate, len(self.bundle.audio)
            if self.paused or self.finished:
                fade = np.maximum(0, 1 - np.arange(1, count + 1) / (rate * 0.01))
                out = self._last_output[None, :] * fade[:, None]
                self._last_output = out[-1].copy()
                self._gain = 0.0
                return out.astype(np.float32)
            start = self.cursor
            valid = count if self.loop else min(count, duration - start)
            out = np.zeros((count, 2), np.float32)
            indices = (start + np.arange(valid)) % duration
            out[:valid] = self.bundle.audio[indices]
            for voice in self.voices:
                a = max(start, voice['start'])
                b = min(start + valid, voice['start'] + len(voice['sample']))
                if b > a:
                    out[a - start:b - start] += voice['sample'][a - voice['start']:b - voice['start']] * (
                        0.04 + 0.06 * voice['strength'])
            step = 1 / (rate * 0.02)
            delta = self.volume - self._gain
            gains = self._gain + np.sign(delta) * np.minimum(abs(delta), np.arange(1, count + 1) * step)
            out *= gains[:, None]
            self._gain = float(gains[-1])
            self.clipped_samples += int(np.count_nonzero(np.abs(out) > 0.95))
            np.clip(out, -0.95, 0.95, out=out)
            self._last_output = out[-1].copy()
            self.cursor += valid
            self.finished = not self.loop and self.cursor >= duration
            self.voices = [v for v in self.voices if v['start'] + len(v['sample']) > self.cursor]
            return out

    def pixels(self, position):
        with self.lock:
            duration, rate = len(self.bundle.audio), self.bundle.rate
            local = min(position, duration - 1) if not self.loop else position % duration
            frame = min(len(self.bundle.lights) - 1, max(0, int(local * self.bundle.fps / rate)))
            out = self.bundle.lights[frame].astype(np.float32)
            idx = np.arange(len(out))
            for event in self.events:
                pixel = np.clip((event['pitch'] - 36) / 60 * (len(out) - 1), 0, len(out) - 1)
                ack_age = (position - event['acknowledgement']) / rate
                if 0 <= ack_age < 0.12:
                    out[max(0, round(pixel) - 2)] += 80 * (1 - ack_age / 0.12)
                age = (position - event['start']) / rate
                if 0 <= age < 2:
                    shape = np.exp(-((idx - pixel) / 1.1) ** 2)
                    color = (130, 180, 210) if event['instrument'] == 'celesta' else (210, 160, 90)
                    out += shape[:, None] * np.asarray(color) * math.exp(-age * 3) * (0.4 + event['strength'] * 0.4)
            if self.color_policy:
                return vary_colors(out, position / rate, self.color_policy, self.color_seed).tobytes()
            return np.clip(out, 0, 255).astype(np.uint8).tobytes()

    def status(self):
        with self.lock:
            return dict(name=self.bundle.name, volume=self.volume, loop=self.loop,
                        paused=self.paused, finished=self.finished,
                        color_variation=bool(self.color_policy),
                        submitted_sample=self.cursor, voices=len(self.voices),
                        accepted=self.accepted, rejected=self.rejected,
                        clipped_samples=self.clipped_samples)
