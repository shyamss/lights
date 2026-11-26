"""Offline beat/rhythm analysis of a recording: spectrogram, per-band onset strength, tempo, beat grid.
usage: python tools/beat_analyze.py rec.wav out.png
"""
import sys
import wave

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from scipy.signal import find_peaks, stft

path, out = sys.argv[1], sys.argv[2]
w = wave.open(path)
rate, ch, sw = w.getframerate(), w.getnchannels(), w.getsampwidth()
raw = np.frombuffer(w.readframes(w.getnframes()), {2: "<i2", 4: "<i4"}[sw]).astype(float)
x = raw.reshape(-1, ch)[:, 0] / (2 ** (8 * sw - 1))
x = x[int(0.15 * rate):]                 # drop power-up click
x -= x.mean()

hop = 512
f, t, Z = stft(x, rate, nperseg=2048, noverlap=2048 - hop)
S = np.abs(Z)
fps = rate / hop

bands = {"bass 40-150 Hz": (40, 150), "low-mid 150-500": (150, 500), "mid 500-2k": (500, 2000), "high 2k-10k": (2000, 10000)}
flux = {}
for name, (lo, hi) in bands.items():
    m = (f >= lo) & (f < hi)
    e = np.log1p(1000 * S[m].sum(0))
    d = np.maximum(0, np.diff(e, prepend=e[0]))   # spectral flux: rises only
    flux[name] = d
total = sum(v / (v.max() + 1e-9) for v in flux.values())

# tempo from autocorrelation of the onset envelope (60-200 BPM)
env = total - np.convolve(total, np.ones(int(fps)) / int(fps), mode="same")
env = np.maximum(env, 0)
ac = np.correlate(env, env, mode="full")[len(env) - 1:]
lags = np.arange(len(ac)) / fps
valid = (lags >= 60 / 200) & (lags <= 60 / 60)
lag = lags[valid][np.argmax(ac[valid])]
bpm = 60 / lag
# beat phase: pick offset that maximizes onset energy on the grid
period = lag * fps
best = max(range(int(period)), key=lambda o: env[np.arange(o, len(env), period).astype(int)].sum())
beats = np.arange(best, len(env), period) / fps
peaks, _ = find_peaks(total, height=np.percentile(total, 90), distance=int(0.1 * fps))

level = np.sqrt(np.convolve(x * x, np.ones(hop) / hop, mode="same"))[::hop]
print(f"duration {len(x)/rate:.1f}s  rms {np.sqrt(np.mean(x*x)):.4f}  peak {abs(x).max():.3f}")
print(f"tempo ~{bpm:.1f} BPM (autocorr strength {ac[valid].max()/ac[0]:.2f}; >0.3 = clear rhythm)")
print(f"onsets: {len(peaks)} ->", " ".join(f"{p/fps:.2f}" for p in peaks[:40]))
for name, d in flux.items():
    print(f"  {name:16s} flux mean {d.mean():.3f} max {d.max():.3f}")

fig, ax = plt.subplots(4, 1, figsize=(14, 11), sharex=True, gridspec_kw={"height_ratios": [1, 3, 2, 1.2]})
tt = np.arange(len(x)) / rate
ax[0].plot(tt, x, lw=0.3, color="k"); ax[0].set_ylabel("waveform")
ax[1].pcolormesh(t, f, 20 * np.log10(S + 1e-7), shading="auto", cmap="magma")
ax[1].set_yscale("log"); ax[1].set_ylim(30, 16000); ax[1].set_ylabel("Hz")
cols = ["tab:red", "tab:orange", "tab:green", "tab:blue"]
for (name, d), c in zip(flux.items(), cols):
    ax[2].plot(t[:len(d)], d / (d.max() + 1e-9) + list(flux).index(name) * 1.1, color=c, lw=0.8, label=name)
ax[2].set_yticks([]); ax[2].legend(loc="upper right", fontsize=8); ax[2].set_ylabel("onset strength / band")
ax[3].plot(t[:len(total)], total, color="purple", lw=0.8)
ax[3].plot(peaks / fps, total[peaks], "x", color="k")
for b in beats:
    for a_ in ax:
        a_.axvline(b, color="cyan", lw=0.6, alpha=0.6)
ax[3].set_ylabel("combined onsets"); ax[3].set_xlabel(f"seconds   (cyan = beat grid at {bpm:.1f} BPM)")
fig.tight_layout(); fig.savefig(out, dpi=80)
