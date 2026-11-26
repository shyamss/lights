"""Run the live beat trackers on a recording and score them against madmom's offline (whole-song) result.

usage (on the Pi, where madmom lives): python3 beat_compare.py REC.wav OUT.json
"""
import json, sys, warnings
import numpy as np
warnings.filterwarnings("ignore")
import aubio
from madmom.io.audio import load_audio_file
from madmom.features.beats import RNNBeatProcessor, DBNBeatTrackingProcessor
from madmom.models import BEATS_LSTM

path, out = sys.argv[1], sys.argv[2]
sig, sr = load_audio_file(path, num_channels=1, sample_rate=44100)
x = sig.astype(np.float32) / (32768.0 if sig.dtype == np.int16 else 1.0)
if sig.dtype == np.int32:
    x = sig.astype(np.float32) / 2 ** 31

# reference: offline bidirectional ensemble (sees the whole clip)
ref = DBNBeatTrackingProcessor(fps=100)(RNNBeatProcessor()(x * 32768.0))

# live madmom (what lightsd runs), keep the activation for plotting
rnn = RNNBeatProcessor(online=True, nn_files=BEATS_LSTM[:1], origin="stream", num_frames=1)
dbn = DBNBeatTrackingProcessor(online=True, fps=100, min_bpm=60, max_bpm=190)
buf = np.zeros(2048, np.float32); live, acts = [], []
for i in range(0, len(x) - 441, 441):
    buf = np.concatenate([buf[441:], x[i:i + 441] * 32768.0])
    a = np.atleast_1d(rnn.process(buf, reset=False)); acts.append(float(a[0]))
    if len(dbn.process_online(a, reset=False)):
        live.append((i + 441) / sr)

# aubio (previous tracker)
tempo = aubio.tempo("default", 1024, 512, 44100); au = []
for i in range(0, len(x) - 512, 512):
    if tempo(x[i:i + 512].astype(np.float32))[0]:
        au.append((i + 512) / sr)

def score(est, ref, tol=0.07):
    if not len(est) or not len(ref):
        return 0.0
    hit = sum(1 for r in ref if np.min(np.abs(np.array(est) - r)) < tol)
    p, r = hit / len(est), hit / len(ref)
    return 2 * p * r / (p + r) if p + r else 0.0

def bpm(b):
    return round(60 / float(np.median(np.diff(b))), 1) if len(b) > 2 else 0

rms = float(np.sqrt(np.mean(x ** 2)))
res = {"duration": len(x) / sr, "rms": rms, "ref": list(map(float, ref)), "madmom_live": live, "aubio": au,
       "activation": acts}
open(out, "w").write(json.dumps(res))
print(f"clip {len(x)/sr:.1f} s rms {rms:.4f}")
for k in ("ref", "madmom_live", "aubio"):
    b = res[k]
    late = [round(min(e - r for e in b if abs(e - r) < 0.15) * 1000) for r in ref if any(abs(e - r) < 0.15 for e in b)] if k != "ref" else []
    print(f"{k:12s} beats {len(b):3d} bpm {bpm(b):6.1f}  F(±70ms vs ref) {score(b, ref) if k != 'ref' else 1:.2f}"
          + (f"  median offset {np.median(late):+.0f} ms" if late else ""))

# live madmom + predictive clock (what lightsd now runs)
sys.path.insert(0, sys.argv[3] if len(sys.argv) > 3 else ".")
from lightsd.audio import BeatClock
clock, pred = BeatClock(0.10), []
li = set(round(b * sr) for b in live)
t = 0.0
for i in range(0, len(x) - 441, 441):
    t = (i + 441) / sr
    rep = round(t * sr) in li
    bpm_now = 60 / np.median(np.diff([b for b in live if b <= t][-6:])) if sum(b <= t for b in live) > 2 else 0
    if clock.update(t, rep, bpm_now):
        pred.append(t)
res["madmom_clock"] = pred
open(out, "w").write(json.dumps(res))
late = [round(min(e - r for e in pred if abs(e - r) < 0.15) * 1000) for r in ref if any(abs(e - r) < 0.15 for e in pred)]
print(f"{'mm+clock':12s} beats {len(pred):3d} bpm {bpm(pred):6.1f}  F(±70ms vs ref) {score(pred, ref):.2f}"
      + (f"  median offset {np.median(late):+.0f} ms" if late else ""))
