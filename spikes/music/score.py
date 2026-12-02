"""SPIKE (throwaway): one score -> MIDI audio + LED frames, note-for-pixel aligned.

Every note carries a light gesture. The same event list is written to MIDI (rendered by fluidsynth
with a GM soundfont), post-processed (reverb, saturation, filter sweeps), and drawn onto the
100-pixel strip at 60 fps. Two outputs:
  - "tidewater": a composed piece in 3 movements + coda
  - "endless":   a generator reusing the same motifs with variations, steered by a simulated
                 "room energy" signal (stand-in for sensors)

    python spikes/music/score.py [tidewater|endless|all]
"""
from __future__ import annotations

import math
import random
import struct
import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
from scipy import signal

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from lightsd.strip_video import StripRenderer  # noqa: E402

OUT = Path(__file__).parent / "out"
SF2 = "/home/shyam/projects/thanks-a-lot/sf/GeneralUser-GS.sf2"
SR, FPS, N = 48000, 60, 100

# ----------------------------------------------------------------------------- instruments
# name: (channel, GM program, gesture, rgb, pan_follows_pitch)
INSTR = {
    "strings":  (0, 48, "glow",  (40, 70, 255), False),
    "celesta":  (1, 8, "spark",  (200, 220, 255), True),
    "harp":     (2, 46, "spark", (0, 230, 180), True),
    "flute":    (3, 73, "lead",  (255, 255, 200), True),
    "clarinet": (4, 71, "lead",  (120, 255, 120), True),
    "bass":     (5, 45, "floor", (60, 0, 160), False),
    "brass":    (6, 61, "swell", (255, 120, 0), False),
    "timpani":  (7, 47, "flash", (255, 30, 0), False),
    "piano":    (8, 0, "lead",   (255, 190, 120), True),
    "choir":    (10, 52, "glow", (255, 120, 200), False),
    "sea":      (11, 122, "wave", (0, 60, 120), False),
    "bird":     (12, 123, "chirp", (180, 255, 60), True),
    "revcym":   (13, 119, "sweep", (220, 220, 255), False),
    "marimba":  (14, 12, "spark", (255, 200, 0), True),
    "trem":     (15, 48, "spark", (170, 25, 10), False),     # string tremolo: one ember per note
    "crash":    (9, None, "flash", (255, 255, 255), False),   # GM drum channel, note 49
}


@dataclass
class Note:
    t: float        # seconds
    dur: float
    pitch: int
    vel: int
    inst: str


@dataclass
class Track:
    notes: list[Note] = field(default_factory=list)
    scenes: list[tuple[float, tuple]] = field(default_factory=list)   # (t, background rgb)
    fx: list[tuple[float, float, float, float]] = field(default_factory=list)  # (t, cutoff Hz, drive, wet)
    log: list[str] = field(default_factory=list)


class Writer:
    """Places beat-time material at a seconds cursor with a tempo."""

    def __init__(self, track: Track):
        self.tr, self.t0, self.bpm = track, 0.0, 120.0

    def section(self, bpm, bg, fx, label):
        self.bpm = bpm
        self.tr.scenes.append((self.t0, bg))
        self.tr.fx.append((self.t0, *fx))
        self.tr.log.append(f"{self.t0:7.2f}s  {label}  ({bpm} bpm)")

    def sec(self, beats):
        return beats * 60.0 / self.bpm

    def note(self, beat, dur, pitch, vel, inst):
        self.tr.notes.append(Note(self.t0 + self.sec(beat), self.sec(dur), int(pitch), int(max(1, min(127, vel))), inst))

    def advance(self, beats):
        self.t0 += self.sec(beats)


# ----------------------------------------------------------------------------- motifs (beats, pitches)
D = 62
PROG_A = [(D, "m"), (D - 4, "M"), (D + 3, "M"), (D - 2, "M")]          # Dm Bb F C
PROG_B = [(D - 7, "m"), (D - 4, "M"), (D - 5, "M"), (D - 5, "M")]       # Gm Bb A A
THEME = [(0, 1, 12), (1, 1, 15), (2, 1.5, 19), (3.5, .5, 17), (4, .5, 15), (4.5, .5, 14), (5, 1, 12), (6, 2, 7)]


def triad(root, q):
    return [root, root + (3 if q == "m" else 4), root + 7]


def theme(w, beat, inst, base=D, vel=90, invert=False, retro=False, aug=1.0, frag=False):
    m = THEME[:4] if frag else THEME
    if retro:
        span = max(b + d for b, d, _ in m)
        m = sorted((span - b - d, d, p) for b, d, p in m)
    for b, d, p in m:
        iv = p - 12
        p2 = base + 12 + (-iv if invert else iv)
        w.note(beat + b * aug, d * aug * 0.95, p2, vel, inst)


def chorale(w, beat, prog, inst="strings", vel=60, octave=0, bars_per=1):
    for i, (r, q) in enumerate(prog):
        for p in triad(r + octave, q) + [r + octave - 12]:
            w.note(beat + i * 4 * bars_per, 4 * bars_per, p, vel, inst)


def ostinato(w, beat, prog, inst="harp", vel=70, octave=0, sub=0.5):
    pat = [0, 7, 12, 15, 19, 15, 12, 7]
    for i, (r, q) in enumerate(prog):
        third = 3 if q == "m" else 4
        steps = int(4 / sub)
        for k in range(steps):
            iv = pat[k % 8]
            iv = {15: 12 + third, 3: third}.get(iv, iv)
            w.note(beat + i * 4 + k * sub, sub * 0.9, r - 12 + octave + iv, vel - (0 if k % 2 == 0 else 15), inst)


def bassline(w, beat, prog, inst="bass", vel=85):
    for i, (r, _) in enumerate(prog):
        w.note(beat + i * 4, 1.5, r - 24, vel, inst)
        w.note(beat + i * 4 + 2, 1.5, r - 17, vel - 15, inst)


def sparkles(w, beat, prog, rng, density=1.0, inst="celesta", vel=55):
    for i, (r, q) in enumerate(prog):
        b = 0.0
        while b < 4:
            b += rng.choice([0.5, 1, 1.5]) / density
            if b < 4:
                w.note(beat + i * 4 + b, 0.5, rng.choice(triad(r, q)) + rng.choice([12, 24]), vel + rng.randint(-10, 10), inst)


def tremolo(w, beat, prog, inst="trem", vel=50, rate=0.25):
    for i, (r, q) in enumerate(prog):
        for k in range(int(4 / rate)):
            for p in triad(r, q):
                w.note(beat + i * 4 + k * rate, rate * 0.9, p, vel + (12 if k % 4 == 0 else 0), inst)


def gliss(w, beat, start, span_beats, notes=22, inst="harp", vel=80):
    scale = [0, 2, 3, 5, 7, 9, 10]
    for k in range(notes):
        p = start + 12 * (k // 7) + scale[k % 7]
        w.note(beat + span_beats * k / notes, 0.5, p, vel, inst)


def timpani(w, beat, prog, vel=100, roll_last=False):
    for i, (r, _) in enumerate(prog):
        w.note(beat + i * 4, 1, r - 24, vel, "timpani")
        w.note(beat + i * 4 + 2, 1, r - 17, vel - 20, "timpani")
    if roll_last:
        for k in range(16):
            w.note(beat + 12 + k * 0.25, 0.25, prog[-1][0] - 24, 60 + k * 4, "timpani")


def swell_into(w, beat_end, beats=4):
    w.note(beat_end - beats, beats, 60, 90, "revcym")


# ----------------------------------------------------------------------------- composed piece
def tidewater() -> Track:
    tr, rng = Track(), random.Random(7)
    w = Writer(tr)
    # I. Dawn — chorale, sea, first sparkles, birds, theme on flute
    w.section(72, (0, 3, 14), (2500, 0.0, 0.45), "I. Dawn")
    w.note(0, 48, 40, 70, "sea")
    chorale(w, 0, PROG_A, vel=45)
    chorale(w, 16, PROG_A, vel=55)
    chorale(w, 32, PROG_A, vel=62)
    chorale(w, 32, PROG_A, inst="choir", vel=45, octave=12)
    sparkles(w, 8, PROG_A, rng, density=0.5)
    sparkles(w, 24, PROG_A, rng, density=1.0)
    for b in (18, 21, 27, 30, 33):
        w.note(b, 0.5, rng.choice([84, 88, 91]), 70, "bird")
    theme(w, 32, "flute", vel=80)
    theme(w, 40, "flute", vel=85, invert=True)
    swell_into(w, 48)
    w.advance(48)
    # II. Current — ostinato, pizz bass, theme passed between winds, stretto
    w.section(104, (0, 10, 8), (5000, 0.15, 0.3), "II. Current")
    w.note(0, 0.5, 49, 90, "crash")
    for k in range(2):
        ostinato(w, k * 32, PROG_A)
        ostinato(w, k * 32 + 16, PROG_B)
        bassline(w, k * 32, PROG_A)
        bassline(w, k * 32 + 16, PROG_B)
    chorale(w, 0, PROG_A + PROG_B, vel=40)
    theme(w, 8, "clarinet", vel=90)
    theme(w, 24, "flute", vel=90, invert=True)
    theme(w, 40, "clarinet", base=D + 3, vel=95)                   # relative major
    for k in range(4):                                             # stretto of fragments
        theme(w, 48 + k * 3, "flute" if k % 2 else "clarinet", base=D + 5 * k % 12, vel=90 + k * 5, frag=True)
    swell_into(w, 64)
    w.advance(64)
    # III. Storm — timpani, brass augmented theme, string tremolo, harp gliss
    w.section(120, (14, 2, 0), (9000, 0.55, 0.35), "III. Storm")
    w.note(0, 0.5, 49, 120, "crash")
    tremolo(w, 0, PROG_A + PROG_B, vel=48)
    tremolo(w, 32, PROG_A + PROG_B, vel=58)
    timpani(w, 0, PROG_A + PROG_B)
    timpani(w, 32, PROG_A + PROG_B, vel=110, roll_last=True)
    theme(w, 0, "brass", base=D - 12, vel=100, aug=2.0)
    theme(w, 16, "brass", base=D - 7, vel=105, aug=2.0)
    gliss(w, 28, 50, 4)
    w.note(32, 0.5, 49, 120, "crash")
    theme(w, 32, "brass", base=D - 12, vel=115)
    theme(w, 40, "brass", base=D - 9, vel=118, frag=True)
    theme(w, 44, "brass", base=D - 5, vel=122, frag=True)
    gliss(w, 60, 62, 4, notes=28)
    w.advance(64)
    # Coda — solo piano, sea returns, single pixel at the end
    w.section(66, (2, 2, 10), (3000, 0.0, 0.6), "Coda")
    w.note(0, 0.5, 49, 80, "crash")
    w.note(0, 24, 40, 50, "sea")
    chorale(w, 0, PROG_A, vel=38)
    theme(w, 2, "piano", vel=70, retro=True)
    theme(w, 10, "piano", vel=60, aug=1.5)
    w.note(22, 8, D - 12, 70, "piano")
    w.advance(30)
    tr.end = w.t0
    return tr


# ----------------------------------------------------------------------------- endless generator
CHARACTERS = {
    #           bpm  background     fx (cutoff, drive, wet)
    "dawn":    (72, (0, 3, 14), (2500, 0.0, 0.5)),
    "current": (104, (0, 10, 8), (5000, 0.15, 0.3)),
    "storm":   (120, (14, 2, 0), (9000, 0.55, 0.35)),
}


def energy_sensor(t, seed=3):
    """Simulated room energy 0..1 (stand-in for mic level / motion / time of day)."""
    r = random.Random(seed)
    ph = [r.random() * 6.28 for _ in range(3)]
    e = 0.5 + 0.3 * math.sin(t / 37 + ph[0]) + 0.15 * math.sin(t / 13 + ph[1]) + 0.08 * math.sin(t / 5 + ph[2])
    return min(1.0, max(0.0, e))


def endless(seconds=180.0, seed=11) -> Track:
    tr, rng = Track(), random.Random(seed)
    w = Writer(tr)
    prev = None
    keys = [0, 3, 5, -2, 7]
    while w.t0 < seconds:
        e = energy_sensor(w.t0)
        ch = "dawn" if e < 0.38 else "current" if e < 0.68 else "storm"
        bpm, bg, fx = CHARACTERS[ch]
        key = rng.choice(keys) if rng.random() < 0.35 else (keys[0] if prev is None else tr._key)
        tr._key = key
        prog = [(r + key, q) for r, q in rng.choice([PROG_A, PROG_B, PROG_A[::-1]])]
        var = dict(invert=rng.random() < 0.3, retro=rng.random() < 0.2,
                   frag=e > 0.75 and rng.random() < 0.5, aug=2.0 if e < 0.25 else 1.0)
        lead = {"dawn": rng.choice(["flute", "piano"]), "current": rng.choice(["clarinet", "flute"]),
                "storm": "brass"}[ch]
        if ch != prev:
            if prev is not None:
                swell_into(w, 0, beats=2)                       # land the change on a downbeat
            w.section(bpm, bg, fx, f"{ch:8s} e={e:.2f} key{key:+d} lead={lead} {var}")
            w.note(0, 0.5, 49, 70 + int(50 * e), "crash")
        else:
            tr.log.append(f"{w.t0:7.2f}s    phrase e={e:.2f} key{key:+d} lead={lead} {var}")
        vel = 50 + int(50 * e)
        chorale(w, 0, prog, vel=vel - 15)
        if ch == "dawn":
            w.note(0, 16, 40, 50, "sea")
            sparkles(w, 0, prog, rng, density=0.4 + e)
            if rng.random() < 0.5:
                chorale(w, 0, prog, inst="choir", vel=40, octave=12)
            if rng.random() < 0.4:
                w.note(rng.choice([3, 7, 11]), 0.5, 88, 60, "bird")
        elif ch == "current":
            ostinato(w, 0, prog, inst=rng.choice(["harp", "marimba"]), vel=vel)
            bassline(w, 0, prog, vel=vel)
        else:
            tremolo(w, 0, prog, vel=vel - 10)
            timpani(w, 0, prog, vel=vel + 10, roll_last=rng.random() < 0.4)
            if rng.random() < 0.5:
                gliss(w, 12, 50 + key, 4)
        if rng.random() < 0.8:
            theme(w, rng.choice([0, 4, 8]) if var["aug"] == 1 else 0, lead, base=D + key + (-12 if lead == "brass" else 0),
                  vel=vel + 20, **var)
        prev = ch
        w.advance(16)
    tr.end = w.t0
    return tr


# ----------------------------------------------------------------------------- MIDI
def write_midi(tr: Track, path: Path):
    tps = 1920  # ticks/second at 120 bpm, 960 PPQ
    ev = []
    used = {k: v for k, v in INSTR.items() if any(n.inst == k for n in tr.notes)}
    for name, (ch, prog, *_r) in used.items():
        if prog is not None:
            ev.append((0, 0, bytes([0xC0 | ch, prog])))
        ev.append((0, 0, bytes([0xB0 | ch, 7, 110])))
        ev.append((0, 0, bytes([0xB0 | ch, 10, 64])))
    for n in tr.notes:
        ch, _p, gesture, _c, pan = INSTR[n.inst]
        pitch = 49 if n.inst == "crash" else n.pitch
        on, off = round(n.t * tps), round((n.t + n.dur) * tps)
        if pan:   # stereo position follows pixel position
            ev.append((on, 1, bytes([0xB0 | ch, 10, int(16 + 96 * pos_of(n.pitch) / (N - 1))])))
        ev.append((on, 2, bytes([0x90 | ch, pitch, n.vel])))
        ev.append((off, 0, bytes([0x80 | ch, pitch, 0])))
    ev.sort(key=lambda e: (e[0], e[1]))
    data, last = bytearray(b"\x00\xff\x51\x03\x07\xa1\x20"), 0   # tempo 500000 us/qn
    for tick, _o, msg in ev:
        d = tick - last
        last = tick
        vl = [d & 0x7F]
        while d > 0x7F:
            d >>= 7
            vl.insert(0, (d & 0x7F) | 0x80)
        data += bytes(vl) + msg
    data += b"\x00\xff\x2f\x00"
    path.write_bytes(b"MThd" + struct.pack(">IHHH", 6, 0, 1, 960) + b"MTrk" + struct.pack(">I", len(data)) + data)


# ----------------------------------------------------------------------------- audio (synth + FX)
def render_audio(tr: Track, mid: Path, wav: Path):
    raw = wav.with_suffix(".dry.wav")
    subprocess.run(["fluidsynth", "-ni", "-q", "-g", "0.5", "-r", str(SR), "-F", str(raw), SF2, str(mid)], check=True)
    from scipy.io import wavfile
    _sr, x = wavfile.read(raw)
    x = x.astype(np.float32) / 32768.0
    total = int((tr.end + 4) * SR)
    x = np.pad(x, ((0, max(0, total - len(x))), (0, 0)))[:total]
    # automation curves from section fx (smoothed 2 s ramps)
    t = np.arange(total) / SR
    keys = sorted(tr.fx)

    def curve(idx):
        v = np.full(total, keys[0][idx], np.float32)
        for (t0, *vals) in keys[1:]:
            a = np.clip((t - t0 + 1.0) / 2.0, 0, 1)
            v = v * (1 - a) + vals[idx - 1] * a
        return v
    cutoff, drive, wet = curve(1), curve(2), curve(3)
    # 1) waveshaping: tanh saturation, drive automated per movement
    g = 1 + 6 * drive[:, None]
    x = np.tanh(x * g) / np.tanh(g) * (0.6 + 0.4 / g)
    # 2) time-varying low-pass (block-wise biquad, state carried)
    y, zi, B = np.empty_like(x), None, 512
    for s in range(0, total, B):
        sos = signal.butter(2, min(cutoff[s], SR * 0.45), fs=SR, output="sos")
        if zi is None:
            zi = np.zeros((sos.shape[0], 2, 2))
        y[s:s + B], zi = signal.sosfilt(sos, x[s:s + B], axis=0, zi=zi)
    # 3) convolution hall reverb (synthetic decaying noise IR, decorrelated L/R)
    rng = np.random.default_rng(1)
    n_ir = int(3.2 * SR)
    env = np.exp(-np.arange(n_ir) / (0.9 * SR))
    ir = rng.standard_normal((n_ir, 2)) * env[:, None]
    ir = signal.sosfilt(signal.butter(1, 4000, fs=SR, output="sos"), ir, axis=0)
    ir /= np.sqrt((ir ** 2).sum(axis=0))
    rev = np.stack([signal.fftconvolve(y[:, c], ir[:, c])[:total] for c in range(2)], axis=1)
    out = y * (1 - 0.5 * wet[:, None]) + rev * wet[:, None] * 0.8
    out *= 0.89 / max(1e-6, np.abs(out).max())
    wavfile.write(wav, SR, (out * 32767).astype(np.int16))
    raw.unlink()


# ----------------------------------------------------------------------------- lights
def pos_of(pitch):
    return float(np.clip((pitch - 36) / 60 * (N - 1), 0, N - 1))


RELEASE = {"spark": 0.5, "glow": 1.2, "lead": 1.0, "floor": 0.4, "swell": 1.0, "flash": 0.5,
           "wave": 2.0, "chirp": 0.25, "sweep": 0.05}


def render_lights(tr: Track):
    idx = np.arange(N, dtype=np.float32)
    center = (N - 1) / 2
    nframes = int((tr.end + 4) * FPS)
    notes = sorted(tr.notes, key=lambda n: n.t)
    frames, active, k = [], [], 0
    scenes = sorted(tr.scenes)
    for f in range(nframes):
        t = f / FPS
        while k < len(notes) and notes[k].t <= t:
            active.append(notes[k])
            k += 1
        _ch, _p, g0, _c, _pan = INSTR["strings"]
        # background scene, crossfaded over 2 s at movement boundaries
        bg = np.array(scenes[0][1], np.float32)
        for t0, c in scenes[1:]:
            a = np.clip((t - t0 + 0.5) / 2.0, 0, 1)
            bg = bg * (1 - a) + np.array(c, np.float32) * a
        img = np.tile(bg, (N, 1))
        keep = []
        for n in active:
            _ch, _p, g, col, _pan = INSTR[n.inst]
            end = n.t + n.dur
            if t > end + RELEASE[g]:
                continue
            keep.append(n)
            lt, v = t - n.t, n.vel / 127.0
            rel = 1.0 if t <= end else max(0.0, 1 - (t - end) / RELEASE[g])
            col = np.array(col, np.float32)
            p = pos_of(n.pitch)
            if g == "spark":
                b = v * math.exp(-5 * lt)
                shape = np.exp(-((idx - p) / 0.8) ** 2)
            elif g == "lead":
                b = v * (0.6 + 0.4 * math.exp(-3 * lt)) * rel ** 2
                shape = np.exp(-((idx - p) / 1.4) ** 2)
            elif g == "glow":
                b = v * 0.55 * min(1, lt / 0.4) * rel
                shape = np.exp(-((idx - p) / 9) ** 2)
            elif g == "swell":
                b = v * min(1, lt / 0.15) * (0.5 + 0.5 * math.exp(-2 * lt)) * rel
                shape = np.exp(-((idx - p) / 4) ** 2)
            elif g == "floor":
                b = v * 0.35 * math.exp(-4 * lt)
                shape = 0.4 + 0.6 * np.exp(-(np.minimum(idx, N - 1 - idx) / 10) ** 2)
            elif g == "flash":
                b = v * math.exp(-7 * lt)
                b *= 1.0 if n.inst == "crash" else 0.5
                shape = 1.0 if n.inst == "crash" else np.exp(-((idx - center) / 12) ** 2)
            elif g == "wave":
                b = 0.9 * min(1, lt / 2) * rel
                shape = 0.5 + 0.5 * np.sin(idx * 0.12 - t * 1.3) * np.sin(idx * 0.05 + t * 0.4)
            elif g == "chirp":
                b = v * math.exp(-10 * lt)
                shape = np.exp(-((idx - p) / 0.7) ** 2) + np.exp(-((idx - p - 3) / 0.7) ** 2) * (lt > 0.06)
            elif g == "sweep":   # reverse cymbal: light converges from both ends onto the centre
                prog = min(1.0, lt / max(n.dur, 1e-3))
                front = center * (1 - prog)
                b = v * prog ** 2 * rel
                shape = np.exp(-((np.abs(idx - center) - front) / 3) ** 2)
            img += (np.asarray(shape, np.float32)[..., None] if np.ndim(shape) else shape) * col * b
        active = keep
        frames.append(np.clip(img, 0, 255).astype(np.uint8))
    return frames


def write_av(frames, wav: Path, mp4: Path):
    r = StripRenderer(N)
    h = 48
    cmd = ["ffmpeg", "-loglevel", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{r.width}x{h}",
           "-r", str(FPS), "-i", "-", "-i", str(wav),
           "-vf", "scale=1600:96:flags=lanczos,pad=1600:400:0:152:black",
           "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-pix_fmt", "yuv420p",
           "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart", str(mp4)]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    for fr in frames:
        proc.stdin.write(r.frame(fr).tobytes())
    proc.stdin.close()
    assert proc.wait() == 0


def timeline_png(frames, path: Path, step=6):
    sys.path.insert(0, str(ROOT))
    from lightsd.cli import write_png
    rows = [bytes(np.repeat(fr, 4, axis=0).reshape(-1)) for fr in frames[::step]]
    write_png(str(path), rows, N * 4)


def build(name):
    tr = tidewater() if name == "tidewater" else endless()
    OUT.mkdir(exist_ok=True)
    mid, wav = OUT / f"{name}.mid", OUT / f"{name}.wav"
    write_midi(tr, mid)
    render_audio(tr, mid, wav)
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", str(wav), "-b:a", "256k", str(wav.with_suffix(".mp3"))], check=True)
    frames = render_lights(tr)
    write_av(frames, wav, OUT / f"{name}.mp4")
    timeline_png(frames, OUT / f"{name}_timeline.png")
    (OUT / f"{name}_log.txt").write_text("\n".join(tr.log) + "\n")
    print(f"{name}: {tr.end:.1f}s, {len(tr.notes)} notes")
    print("\n".join(tr.log))


if __name__ == "__main__":
    which = sys.argv[1] if len(sys.argv) > 1 else "all"
    for nm in (["tidewater", "endless"] if which == "all" else [which]):
        build(nm)
