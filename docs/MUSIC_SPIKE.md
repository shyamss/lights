# Reactive music spike

## Review target

Demonstrate the chosen direction: a fixed, pre-scored audio/light backdrop with
pre-rendered one-shot notes mixed over it in response to external stimuli.
This is an offline experiment under `spikes/music/`, not a lightsd integration.

The backdrop is Tidewater, unchanged in its composition and timing. A deterministic
sequence of **simulated** room events exercises quiet passages, bursts, movement
changes, and the different tempos. It is not a microphone recording or a claim
that playback echo has been removed.

Each accepted stimulus has two responses:

1. A small, immediate pixel acknowledgement, visible on the next video frame.
2. A musical note and its light gesture on the next eighth-note boundary.

Quantization follows the current movement's local beat grid. An upcoming movement
boundary takes precedence over a grid point that would fall in the next movement.
The sound and gesture share the same scheduled sample index; video still has
60 fps granularity, and the soundfont has its own attack envelope.

## What to assess

- Does the immediate acknowledgement make the response feel connected to the stimulus?
- Does eighth-note quantization feel musical or too delayed in the slow movements?
- Can the overlay notes be heard and their gestures distinguished from the backdrop?
- Does the burst limit leave enough space in the composition?
- Do the one-shot instruments and their effects fit the surrounding movement?

The sample bank uses the existing FluidSynth soundfont and audio effect algorithms.
Rendering notes independently does not reproduce the exact result of running the
whole combined performance through a nonlinear or time-varying effects chain.
This spike tests whether the resulting sound is a useful musical approximation.

## Run and review

```sh
# Only needed if the original backdrop is missing:
.venv/bin/python spikes/music/score.py tidewater

.venv/bin/python spikes/music/overlays.py
.venv/bin/python -m pytest tests/ spikes/music/test_overlays.py -q
```

Dependencies are the original spike's numpy/scipy environment, FluidSynth, its GM
soundfont, and ffmpeg with H.264/AAC encoding and the libass subtitle filter.
The caption step checks ffmpeg on PATH and `/usr/bin/ffmpeg`, since this machine's
Homebrew build omits libass. Pass `--soundfont PATH`, `--backdrop PATH`, or `--out DIR`
to use other locations. The backdrop must be the current Tidewater render in
48 kHz stereo signed 16-bit WAV format, including its four-second tail.

Outputs under `spikes/music/out/reactive/`:

- `reactive.mp4`: full strip simulation with audio and burned-in stimulus captions.
- `reactive.mp3` / `reactive.wav`: the mixed performance.
- `backdrop.wav`: the original backdrop at exactly the same gain used in the mix.
- `overlay_only.wav`: isolated overlay voices at their scheduled positions.
- `timeline.png`: pixels horizontally, time vertically.
- `events.json` / `events.srt`: event decisions, timestamps, gains, provenance, and captions.
- `samples/`: 12 cached note samples and a manifest identifying their soundfont,
  renderer source, FluidSynth version, and effects settings.

The vocabulary is D-minor notes D5/F5/A5, played by celesta, harp, or piano depending
on the movement. It is intentionally small and is not a chord-aware arranger.
Stimuli are scripted in `scripted_stimuli`; accepted events use a 180 ms cooldown.
Overlapping voices add together, including when two stimuli reach the same grid point.
Both comparison and mixed audio receive a fixed backdrop gain of 0.6 and the same
final headroom adjustment. Velocity scales the sampled voice's gain, rather than
selecting different recorded velocity layers.

## Observed results (2026-12-01)

- Full demo: approximately 140.18 seconds, 1600 x 400, 60 fps, H.264/AAC;
  audio and video both start at timestamp zero.
- 28 scripted stimuli: 18 accepted, 10 rejected; all four movements exercised.
- Maximum scheduled wait in this sequence: 370 ms. The theoretical eighth-note
  wait in the slowest movement (66 BPM) is approximately 455 ms.
- Peak mixed PCM amplitude: 0.5333; no clipped PCM samples, final common gain 1.0.
- Independently rebuilding the overlay from the cached samples and recorded sample
  positions matches the exported PCM to within one quantization unit. The exported
  mix equals the comparison backdrop plus overlays to within one PCM unit.
- The light sum saturates 70 individual color-channel values across the full render
  before acknowledgements; this is additive LED color clipping, not audio clipping.
- 33 Python tests pass, including seven spike tests for grid/boundary behavior,
  rejection, sample placement, overlap, common gain, and frame rounding.
- A video frame was inspected to verify the strip and caption layout. Musical
  quality and perceived responsiveness still need the owner's listening review.

## Bounds on the conclusion

Offline scheduling proves the relationship between the generated audio and video
timelines. It does not measure speaker latency, USB serial latency, physical LED
timing, audio underruns, Pi CPU use, or live response latency.

Ignoring microphone transients near known score onsets is not reliable echo
cancellation: instrument attacks and reverb are extended in time, overlays also
reach the microphone, and external sounds may coincide with the score. A live
follow-up needs the complete mixed output as its reference, measured acoustic
delay, and tests with both playback-only and playback-plus-room-sound inputs.

The product design will also need simultaneous microphone capture and output,
an audio playback clock shared with score scheduling, bounded voice allocation,
pause/loop/stop behavior, and explicit handling of missed audio deadlines.

One-shot samples deliberately bound the vocabulary. Sustained loops, reactive
stems, and arbitrary live synthesis are outside this experiment.
