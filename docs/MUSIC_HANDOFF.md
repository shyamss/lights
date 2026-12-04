# Handoff: audio / music extension for the lights

Status as of 2026-12-02: **first product implementation built**, following the owner's
instruction to proceed beyond the demo. The owner liked the spike but requested more sedate
music. `quiet_hours` replaces dramatic tempo changes and percussion with four gentle movements.
See `docs/MUSIC_PLAYER.md` for the bundle format, runtime architecture, commands, tests, and
remaining room-calibration checks; `docs/MUSIC_SPIKE.md` records the original offline experiment.
The original design notes below are historical context, not the current implementation status.

Latest artistic direction: the owner approved the Christmas cello quartet music
but rejected its four fixed note/color lamps as unimaginative. Music and lights
must support independent scores in thematic harmony, including anticipation,
syncopation, cross-rhythm, delayed responses, visual storytelling, and silence.
Do not default back to MIDI-note visualization. `christmas_reverie` re-scores the
lights while preserving all approved quartet WAV bytes; `tools/music_rescore.py`
generalizes this workflow. The owner selected 75% volume and the R30 PLUS USB
speaker. See `docs/MUSIC_PLAYER.md` and the SDK's independent-visual-score guidance.

Latest rhythmic clarification: loose coordination is welcome only with regular,
unmistakable actual beat synchronization. Do not sustain syncopation or free
phrasing so long that the music/light connection disappears. Build clear
motif-specific beats and downbeat/phrase returns throughout; a common clock or
BPM alone does not satisfy this. Preserve independent storytelling and approved
music while making the rhythmic coordination perceptible.
The current Snow Bells performance revision is `snow_bells_beat_sync`; the original
`snow_bells_icicle_suns` bundle remains as an unchanged audio source/history.

## Intent

Extend the 100-pixel light strip into a holistic audio-visual piece: composed, generated MIDI
music that is aligned with the lights down to a single note ↔ single pixel event (a pixel turning
on or changing level), and whose larger musical structure (movements, pattern changes) lines up
with changes of light scene and flow. Music may be orchestral, single-instrument, include sound
effects, and use audio effects / waveform shaping (reverb, filters, saturation) as part of the
experience. Final playback is through the Orange Pi's audio jack; testing happens on the dev PC.

## Decisions made by the owner

1. **Both composed and generative.** Composed movements and motifs are the vocabulary; an endless
   mode reuses them with variations and re-arrangement that responds to the senses.
2. **Pre-render on the dev PC is fine** (the Pi doesn't have to synthesize the whole piece).
3. **Keep external sound / sensory reactivity.** Stimuli (mic today, other sensors later) can
   trigger pixel events, and the music should stay synchronized with those reactions too.
4. **Shape = fixed backdrop + reactive overlays.** A fixed, pre-scored, pre-rendered backdrop piece
   (audio + MIDI + light score, played exactly as written), with generative / reactively arranged
   overlays on top that respond to stimuli.

## Overlay sound: pre-rendered samples selected for the spike

The owner picked **A for the reactive-overlay spike**. Production architecture still needs review:

- **A. Pre-rendered note samples (recommended).** The dev PC renders each overlay instrument's
  notes (in the backdrop's keys) as one-shot WAVs through the same synth + FX chain. lightsd mixes
  them into a single output stream with the backdrop, so one clock drives both sound and pixels
  (sample-locked). Tiny Pi CPU; overlays sound native to the piece. Limit: fixed vocabulary;
  sustained notes need loops.
- **B. Live synth on the Pi** (fluidsynth + soundfont). Any note, live filtering; but a second
  audio stream to keep in sync, more Pi CPU (lightsd already ~36% with madmom beat tracking), and
  overlays won't match the backdrop's FX.
- **C. Reactive stems.** Backdrop rendered as intensity layers per movement; stimuli fade layers
  in/out. Arrangement-level reactivity, near-zero CPU, no note-level response. Pairs with A.

Recommendation: **A now, C later.**

## Proposals not yet confirmed by the owner

- **Overlay timing:** a stimulus gets an instant small pixel acknowledgement; the musical
  response (note + its light gesture) is quantized to the next 8th of the backdrop's beat grid
  (≤ ~290 ms at 104 bpm) so it lands in rhythm, key and movement character.
- **Mic feedback loop:** the mic will hear the backdrop. Since the Pi knows every backdrop note,
  ignore mic onsets that coincide with known backdrop onsets (or subtract the known signal) and
  react only to the room (claps, voices, new sounds).
- **Output latency:** measure the Pi's audio output latency and delay light frames by that amount
  so sound and pixels coincide in the room.
- Which sensors besides the mic: not discussed yet.

## Current system (relevant parts)

- `lightsd/engine.py` renders animations at 60 fps: `render(t, dt, n, sdk, params)`
  (`docs/ANIMATION_SDK.md`). Animations only *react* to audio via `sdk.audio` (level, 8 bands,
  beat/onset, beat_phase, bpm). Nothing yet tells an animation about upcoming notes or sections —
  this is the main new capability.
- `lightsd/audio.py` `FileAudio`: plays an MP3 out of the Pi jack while feeding it through the same
  analysis (`lights audio play x.mp3`). Existing proof that the Pi can play audio in time with the
  lights; the backdrop player will build on or replace it.
- `animations/christmas.py`: multi-act crossfading show; the light-side model for movements.
- `lightsd/strip_video.py`: renders frames as a realistic strip video (used by the spike).
- Pi: Orange Pi 3 LTS, 4-core ARM, 2 GB, ~7x slower than the PC. Onboard mic on AC200 MIC1.

## Environment facts

- Dev PC has `fluidsynth` 2.6.2 and `ffmpeg` (libx264, aac, libmp3lame); `.venv` has numpy,
  scipy. No `mido`/`pretty_midi` (the spike writes SMF by hand).
- GM soundfont: `/home/shyam/projects/thanks-a-lot/sf/GeneralUser-GS.sf2` (outside this repo —
  copy or reference deliberately when productizing).
- **The dev PC has no working audio output**: PipeWire shows only `auto_null`, `aplay -l` finds
  no sound cards. Listening so far has been via downloaded files. Live testing here needs a
  speaker/USB/HDMI/Bluetooth device set up.

## Original spike (`spikes/music/score.py`, experimental, committed)

One event list drives everything: notes → hand-written MIDI → fluidsynth render → numpy FX
(tanh saturation, block-wise time-varying low-pass, synthetic convolution hall reverb, all
automated per movement) → WAV/MP3; the same notes → pixel gestures at 60 fps → strip MP4 muxed
with the audio, plus a timeline PNG and decision log.

```
.venv/bin/python spikes/music/score.py [tidewater|endless|all]   # ~80 s, outputs in spikes/music/out/
```

- **Mapping:** pitch → pixel position (MIDI 36..96 → 0..99); velocity → brightness; each
  instrument has a gesture (spark, glow, lead trace, floor pulse, swell, flash, sea wave, chirp,
  reverse-cymbal sweep converging on the centre). Stereo pan follows pixel position for melodic
  instruments. Movement backgrounds crossfade over 2 s; changes land on a downbeat with a reverse
  cymbal swell + crash.
- **Tidewater** (136 s): I. Dawn / II. Current / III. Storm / Coda, all built from one D-minor
  theme with inversion, retrograde, augmentation, fragmentation, stretto, relative-major restatement.
- **Endless** (189 s): generator picks character (dawn/current/storm) from a simulated "room
  energy" curve and varies key, theme transform, lead instrument and accompaniment per 4-bar phrase.
- **Sync verified:** fluidsynth file render puts note onsets a constant +6.5–7 ms after the
  scheduled time (sample attack), no drift over 30 s — under half a 60 fps frame.
- **Lesson:** dense material (string tremolo) as wide glows blew the strip out to white; per-note
  small gestures keep note-level detail readable. Light gesture choice must respect density.
- Owner received the MP4/MP3/MIDI outputs; feedback on how it sounds/looks is still pending.

## Suggested next steps

1. Review the reactive demo (`spikes/music/out/reactive/reactive.mp4`): sampled overlay sound,
   immediate acknowledgement, quantized musical response, burst limiting, and movement transitions.
2. Confirm timing / feedback proposals and which sensors; get feedback on music and light mapping.
3. Write and approve the design doc. Likely pieces: a score format (backdrop notes + light score +
   section/beat grid + key map), a dev-PC renderer (backdrop audio, overlay sample bank), a
   lightsd backdrop player owning the single audio output and clock, an overlay engine
   (stimulus → quantized note + gesture), mic self-hearing suppression, latency calibration.
4. Plan (superpowers:writing-plans), then build.
