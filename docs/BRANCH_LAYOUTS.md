# Independent branches for composers

The installation can address multiple named light branches as one synchronized
canvas. Each branch has independent patterns, colors, spatial coordinates and
scratch state, with one shared music clock. This is visual counterpoint within a
piece; it does not require separate audio players or unsynchronized render loops.

The current physical installation remains 100 chained pixels on GPIO16, exposed
as `main`. Adding the software support does not activate additional pins or
change wiring. Example layouts are starting points, not declarations about
connected hardware.

## Configure a layout

`lightsd.json` accepts a `branches` list:

```json
{
  "branches": [
    {"name": "left", "count": 100, "pin": 16},
    {"name": "right", "count": 100, "pin": 17, "reverse": true}
  ]
}
```

When `num_leds` is omitted, the loader derives it from the counts. When present,
it must equal their sum. Names and pins must be unique. The configurable model
accepts one to eight branches and at most 1,000 total pixels. These are software
bounds, not a guarantee of electrical capacity or a particular frame rate.

`reverse` changes the wire direction after rendering. The composer still works
from local 0 to 1; changing a name or direction does not require a firmware
rebuild. Output pin/count changes do require a matching firmware profile.
Examples live in `layouts/two_branches.example.json` and
`layouts/four_branches.example.json`.

Frame packets retain the existing format: flattened RGB pixels in branch order,
with a checksum. The engine reverses individual slices as needed, and the ESP32
routes each contiguous slice to its registered output pin. The physical driver
updates these outputs within the common frame; exact electrical output skew has
not been measured on additional hardware.

## Compose and preview

```python
def render(t, dt, n, sdk, params):
    frame = sdk.canvas()
    left = sdk.branch("left")
    right = sdk.branch("right")
    left.paint(frame, [sdk.hsv(u + t * .02) for u in left.u])
    right.paint(frame, [(220, 60, 10)] * right.n)
    return frame
```

Branch views expose `name`, `n`, `offset`, `slice`, `indices`, local coordinates
`u`, a writable `view(frame)` and independent `state`. A piece may use arbitrary
local timing offsets, motion, palettes, rests or interactions on each branch.
Global cues can still converge all branches at a musical arrival. Flat legacy
animations continue to use the whole canvas unchanged.

```sh
./lights layout layouts/four_branches.example.json
./lights validate animations/branch_counterpoint.py \
  --layout layouts/four_branches.example.json
./lights sim animations/branch_counterpoint.py \
  --layout layouts/four_branches.example.json --seconds 8 \
  --video /tmp/branches.mp4 --poster /tmp/branches.png
```

Video previews show a separate row for each branch in configuration order. The
timeline image remains a flattened logical view. The live local dashboard adds
named branch rows when multiple branches are configured. Its view is logical;
wiring reversal is applied only to the serial output. `GET /api/layout` and
`lights layout` report the authenticated controller layout and compatibility.

## Re-render music for a layout

```sh
.venv/bin/python tools/music_rescore.py \
  --bundle music/out/arabesque_chromatic_night \
  --animation animations/branch_counterpoint.py \
  --layout layouts/four_branches.example.json \
  --out music/out/branch_counterpoint
```

This renders a branch-aware visual score and retains every approved audio/sample
WAV byte. The new bundle records ordered logical branch names and counts; pins
and direction remain controller configuration. Playback rejects an explicit
bundle layout that differs from the controller. Older flat bundles can still
play when their total count matches, but their choreography remains one long
line until reauthored. Combined music previews handle arbitrary pixel counts and
separate branch rows.

## Build a matching ESP32 profile

```sh
./lights layout layouts/four_branches.example.json \
  --firmware-header serial_receiver/branches.h
arduino-cli compile --fqbn esp32:esp32:esp32 serial_receiver
```

The generated header registers each output independently through FastLED. The
tracked default header retains the existing GPIO16/100-pixel wiring. No automatic
flashing is performed. Once the actual wiring is chosen, review its pin use and
power arrangement, build/flash that matching profile, configure the controller,
and render scores for the intended layout. Existing brightness/current limits
remain unchanged.

New firmware reports a fingerprint of ordered pins/counts and its pixel count in
ready/statistics messages. The controller withholds mismatched branch frames
rather than sending the wrong-size packets. Existing single-output firmware is
accepted for the current GPIO16/100-pixel default; multi-output configurations
require the matching profile report.

The status also estimates serial utilization. At 921600 baud, 200 pixels at
60 fps consume about 39% of nominal serial capacity; 400 consume about 78%.
LED transmission, render time and electrical limits also matter. A 1,000-pixel
software limit does not imply that 1,000 pixels can run at 60 fps on this link.

## Verification

All 134 project/music tests passed. Tests cover branch-local state and
coordinates in a sandbox, separate branch colors, physical reversal, mismatched
firmware rejection, authenticated layout reporting, per-branch preview rows and
music re-rendering with byte-identical audio. A focused integration check also
rendered a non-100-pixel, two-branch combined audio/video preview successfully.
The default one-output and example four-output ESP32 sketches both compiled.

The controller software is installed with the existing `main`/100-pixel layout.
The six-piece shuffle playlist and 90% volume were retained. The branch demo was
installed without activation. Additional outputs have been simulated and their
firmware compiled; physical multi-output operation awaits the chosen wiring and
matching firmware flash.
