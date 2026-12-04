# Purposeful reactivity

Read `lightsd/music/source.py`, `transport.py`, `echo.py`, and the reactivity parts
of `docs/MUSIC_PLAYER.md` before changing runtime behavior. Reactivity is part of
the composition, not an automatic requirement to enable the microphone.

## Define the response before wiring a sensor

For each desired stimulus, specify:

- What counts as a meaningful event and what should be ignored.
- Its visual meaning: a motif, journey, texture change, answer, or brief acknowledgement.
- Its musical meaning: a restrained note, motif variation or arrangement decision.
- Each medium's timing relative to the score, including purposeful differences.
- Bounds on frequency, voices, density and loudness, and how the response settles.

For example, a room sound might acknowledge immediately, launch a light journey
off the beat, and answer with a soft note on a later grid point. This is a design
example; the existing runtime does not implement every such mapping automatically.
Do not let repeated stimuli turn a calm piece into a wall of flashes or sound.

## What is implemented

The current music source supports optional microphone capture with SpeexDSP echo
cancellation, plus authenticated manual triggers. Accepted events are scheduled
at the next available eighth-note grid point; samples mix into the same output
stream as the backdrop. The transport currently has a 600 ms trigger cooldown
and a six-voice cap. Inspect these values if the implementation has changed.

The current trigger's visual response is a small immediate pixel acknowledgement
and a simple note gesture. It is not yet a general scene/motif injection API.
When the brief needs richer thematic reactions, different quantization, or
independent reactive cue timing, implement and test that bounded extension rather
than rendering an offline simulation and claiming it is live behavior.

Bundles can reuse pre-rendered samples. The current endless mode loops a fixed
backdrop; looping is not live generative rearrangement. Reactive stems and fully
generative movement selection are possible design directions, not established
production features. Other sensors can call the authenticated trigger endpoint,
but no additional sensor integrations are implied to exist.

For ordinary microphone-only light animations, `sdk.audio` has detected features
and the animation should remain attractive in silence. This is a different mode
from the scored music source; switching audio sources can stop music playback.

## Verify the room path honestly

Check `./lights music status`: a playing composition does not mean `mic` is true.
A manual trigger proves scheduling, not microphone detection. A synthetic room
energy curve is simulated data, not a physical sensor.

The microphone hears both backdrop and overlays. Use the complete mixed output
as the echo reference. Merely ignoring transients near known score onsets cannot
reliably distinguish room sound from playback, and it may hide real coincident
events. SpeexDSP, capture/output timestamps, gate, warmup and acoustic delay all
matter. `--echo-delay-ms` and the gate are calibration settings, not measurements.

The onboard AC200 capture/output path was verified with one stereo duplex stream
at 48 kHz. Separate streams previously stalled or lost reference alignment. The
R30 PLUS USB speaker with the onboard microphone is a different device pairing;
do not assume that the onboard duplex check proves its clock alignment or echo
rejection. Test the actual selected pairing and report any limitation.

When mic use/testing is in scope, begin at the existing or requested speaker level;
first establish playback-only residual and false-trigger behavior, then introduce
real room sounds, including events that coincide with the music. Check missed
events, false events, cooldown, output clipping, voice count, reference errors,
underruns and recovery to rest. Keep captured room audio out of logs and public
artifacts unless the user requests recording/sharing it.

Use muted and synthetic checks for device plumbing and algorithm behavior. They
do not establish audible quality, real acoustic suppression, or preferred room
loudness. Leave reactivity state unchanged unless changing it is requested or
already authorized; disclose whether it is off, simulated, enabled or calibrated.
