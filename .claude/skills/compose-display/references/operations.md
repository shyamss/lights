# Build, operate and verify

Run commands from the Lights checkout. Read `docs/MUSIC_PLAYER.md` for the current
contract and commands; inspect tool `--help` and implementation if anything differs.
This reference is a route through existing tools, not a second schema specification.

## Inspect the live selection

```sh
./lights status
./lights music status
```

For a simple control request, use `./lights music volume VALUE`, `pause`,
`resume`, or `trigger STRENGTH`, and verify the returned state. Do not restart
playback merely to change its volume or pause state.

Record selected source/name, volume, loop/play/mic flags, extra latency and acoustic
delay before switching. Preserve the user's current choices; recent commissions
have used several different volumes, so query current state rather than deriving
a default from an example or a handoff. The installation has used an R30 PLUS USB
speaker. Audio output is configured as `audio.output` in the Pi's
`/home/shyam/lights/lightsd.json`; mic selection uses `audio.device`.

Controller: Orange Pi at `10.0.0.219:8080`, ESP32 connected over USB serial. The CLI
uses existing authentication; do not print token contents. Read the controller's
device list when changing speakers rather than guessing ALSA card numbers, which
can change after reconnect/reboot. Verify the selected playback PCM is running
and unmuted. Hardware driver sharing and 48 kHz/stereo support matter.

## Build assets on the development PC

For sampled instruments, use an explicit soundfont path and FluidSynth.
Electronic compositions can use offline DSP with numpy/scipy; ffmpeg renders
media. No controller synthesis or new API credentials are required for the
existing MIDI/DSP pipeline. `music/out/` holds ignored generated assets.

For visual-only revision of approved music:

```sh
.venv/bin/python tools/music_rescore.py \
  --bundle music/out/christmas_cello_quartet \
  --animation animations/christmas_reverie.py \
  --out music/out/christmas_reverie --preview-volume 0.75
```

This is the existing worked example. Use new names for new revisions: bundles
are immutable, and the animation's `META.name` must match the new bundle name.
The tool copies approved audio, renders a sandboxed independent visual program,
checks hashes and writes a ZIP. The optional preview runs without injected
stimuli. `--no-preview` skips only the media render.

For approved motion with color-only feedback, preserve the motion program and
verify a suitable spatial/timing invariant as well as all WAV hashes. See
`animations/carol_bells_color_journey.py` and `tests/test_carol_chromatic.py` for
one chromatic treatment that preserves the approved per-pixel channel-maximum
envelope. Check full-timeline color development separately; numerical preservation
does not establish the physical display's color appearance.

For new music, study `tools/music_build.py` and the current bundle contract in
`lightsd/music/bundle.py`. Current bundles use 48 kHz stereo 16-bit WAV, 60 fps RGB
frames and a section/sample vocabulary; maximum duration is five minutes and
upload/expanded ZIP size is bounded. Inspect the loader for exact limits. Keep
asset paths inside the bundle. Use controlled levels and avoid changing firmware
brightness/current limits to compensate for a poor visual design.

## Preview and check

For light-program verification:

```sh
./lights sim animations/christmas_reverie.py --seconds 16 \
  --image /tmp/display-timeline.png --video /tmp/display.mp4 --poster /tmp/display.png
```

Choose intervals that exercise the actual scenes, not only an opening black frame.
Inspect images, temporal motion, phase offsets, transitions and loop seam. Desktop
render timing is roughly seven times faster than the Pi; consult the SDK budget.
Pre-rendered bundle playback has a different cost from live animation rendering.
Controller validation remains the check for an uploaded standalone animation.
If it exceeds the budget, fix the measured cost before retrying; do not bypass
validation because a paired bundle uses pre-rendered frames. In the Carol color
revision, replacing repeated large cue-array allocations with binary search over
literal cue times brought validation within budget without changing rendered RGB.
Verify output equivalence when optimizing an approved visual treatment.

For implementation changes, use focused tests and the relevant project suite:

```sh
.venv/bin/python -m pytest tests/ spikes/music/test_overlays.py -q
```

Check musical ensemble and duration, PCM peak/RMS and movement balance, light frame
shape, finite values, hashes when preserving music, and actual timing relationships.
Do not repeatedly rebuild approved audio for a change to visual choreography.
Verify the intended timing relationship through scene transitions and long
passages. For tightly coupled gestures, compare onsets with the actual score or
beat grid. For syncopated, delayed or loosely phrased gestures, check the designed
offsets, development and any intended convergence. Nominal BPM agreement alone
does not prove the relationship works. Account for frame quantization, and
distinguish artistic timing choices from a constant speaker/output delay that
needs latency calibration.
For choreography revisions, also verify the intended travel, holds, gaps and
phrase-wide coverage described in the composition reference. Review the spatial
revision before uploading it; timing correctness alone is insufficient.

## Install and play when authorized

```sh
./lights push animations/christmas_reverie.py
./lights music push music/out/christmas_reverie.zip
./lights music play christmas_reverie --volume 0.75
./lights music status
```

These example values are not defaults for every commission. Preserve current
volume, device, loop, mic and delay settings using the existing source spec/API
when changing the bundle. The current play CLI reads and preserves unspecified
saved options; explicit flags override them. Use `--no-mic`, `--loop` and
`--audible` to reverse a saved mic, once or silent selection when requested.
With no saved options, the source defaults are volume 0.25 and microphone off.
Older installed controller code may still discard options when switching to
`none`; inspect actual returned state rather than assuming a deployment version.

`lights push ... --activate` and `lights play NAME` select standalone animation
mode and exit music mode. For a paired piece, push the animation without activation
and play the music bundle. `music stop` returns to the previously selected animation
with audio analysis disabled; `lights stop` stops both music and frames.

After switching, verify active name/mode, advancing playback, frame rate, selected
output, volume, errors, clipping and underruns. Run a real trigger check when
reactivity is part of the task. If a device open, upload or playback fails, inspect
the concrete error, make a focused correction, and retry only after that correction.
Do not leave a failed or unverified source described as playing; restore the last
working selection when feasible and report a real remaining blocker.

## Share and publish within scope

For an authorized remote preview, use Tailscale Funnel's file route rather than
exposing the project directory. Inspect current routes first; add a distinct path
and preserve unrelated routes. Verify MP4 delivery and byte-range seeking.

```sh
tailscale funnel status
tailscale funnel --bg --set-path /lights-PREVIEW /absolute/path/to/preview.mp4
```

Before building or publishing from a visitor request, use
`.claude/skills/lights-requests/SKILL.md`: the owner chooses queued requests first.
For an authorized direct commission, no queue claim is needed. Keep the public
gallery's "Now showing" consistent with the actual selected published design.
`tools/lights_site.py publish` expects `animations/NAME.py`. It automatically
extracts a scored excerpt when `music/out/NAME_preview.mp4` exists; otherwise it
generates a silent standalone clip. Retain the scored preview when republishing
a composition. If the opening excerpt does not show the important contrasts, use
a continuous passage containing several musical textures in the existing media
table, following its schema and size limits. Verify that the public clip contains
audio and that the main-page player exposes sound controls. Do not change or
redeploy the website itself merely to publish a design.

Verify the public active name and media endpoint after publication. Never include
API credentials, client hashes, room recordings or raw private system details in
public previews or prompts. A deployment/publication request is not a git commit
or push request.
