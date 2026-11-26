"""Benchmark madmom online beat tracking frame-by-frame (as it would run live) on a file.

usage: python3 madmom_bench.py FILE.wav [num_models]
"""
import sys, time, warnings
import numpy as np
warnings.filterwarnings("ignore")
from madmom.audio.signal import FramedSignal
from madmom.features.beats import RNNBeatProcessor, DBNBeatTrackingProcessor
from madmom.models import BEATS_LSTM

path = sys.argv[1]
k = int(sys.argv[2]) if len(sys.argv) > 2 else 1
rnn = RNNBeatProcessor(online=True, nn_files=BEATS_LSTM[:k], origin="stream", num_frames=1)
lo, hi = (float(x) for x in (sys.argv[3:5] if len(sys.argv) > 4 else (60, 200)))
dbn = DBNBeatTrackingProcessor(online=True, fps=100, min_bpm=lo, max_bpm=hi)
frames = FramedSignal(path, frame_size=2048, hop_size=441, origin="online", num_frames=None, num_channels=1)
beats, times, t_rnn = [], [], []
for i, frame in enumerate(frames):
    t0 = time.perf_counter()
    act = np.atleast_1d(rnn.process(frame, reset=False))
    t1 = time.perf_counter()
    b = dbn.process_online(act, reset=False)
    t_rnn.append(t1 - t0)
    times.append(time.perf_counter() - t0)
    if len(b):
        beats.append(i / 100.0)
times = np.array(times) * 1000
print(f"models={k} frames={len(times)} avg {times.mean():.2f} ms  p99 {np.percentile(times, 99):.2f} ms  max {times.max():.2f} ms "
      f"(budget 10 ms/frame = {times.mean() / 10 * 100:.0f}% of one core)")
print(f"  of which rnn+features {np.mean(t_rnn) * 1000:.2f} ms, dbn {times.mean() - np.mean(t_rnn) * 1000:.2f} ms")
print(f"{len(beats)} beats:", " ".join(f"{b:.2f}" for b in beats))
if len(beats) > 4:
    ibi = np.diff(beats[2:])
    print(f"median interval {np.median(ibi):.3f} s = {60 / np.median(ibi):.1f} BPM, jitter (std) {ibi.std() * 1000:.0f} ms")
