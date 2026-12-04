# Animation SDK

How to write an animation for the lights. This file is the single source of truth for both
humans and LLMs: give it verbatim as the system prompt when generating animations from a prompt.

## The rig

- The current default is one logical branch named `main`. Configurable layouts
  can expose up to eight named branches; `n` is their total pixel count. Query
  `lights layout` for the active layout. See `docs/BRANCH_LAYOUTS.md` for setup,
  branch-aware music rendering and firmware profiles.
- One strip of **100 RGB pixels** (two 50-pixel WS2811 strings chained). Index 0 is the start
  of the strip, 99 the far end. Frames run at **60 fps**.
- Output values are 0–255 per channel. Design at full range and leave configured
  firmware brightness/current limits unchanged. The checked-in receiver currently
  uses brightness 255/255 and a 5 A power limit; installed firmware may differ.
  Do not assume the historical 80/255 brightness cap is still active.
- LEDs are additive light: (0, 0, 0) is off, not "black paint". Dark backgrounds with bright
  accents read best. Very low values (< ~8) look stepped; use `sdk.gamma` for smooth fades.

## File contract
One Python file per animation. Required: `render`. Optional: `META`, `PARAMS`, `setup`.

```python
META = {
    "name": "ember_pulse",            # lowercase, digits, underscore; starts with a letter; <= 40 chars
    "description": "One sentence describing what it looks like",
    "audio": True,                    # True if it reacts to sound
}
PARAMS = {"speed": 1.0, "hue": 0.05}  # tunable live via the API; numbers, bools or strings only


def setup(sdk):                       # optional, runs once when the animation is loaded
    sdk.state["trail"] = sdk.Trail(sdk.n)


def render(t, dt, n, sdk, params):    # called every frame
    ...
    return pixels                     # list of n (r, g, b) tuples, or numpy array shape (n, 3)
```

- `t`: seconds since this animation started. `dt`: seconds since the previous frame (~0.0167).
- `n`: pixel count (100). Always use `n`; never hard-code 100.
- `params`: the current `PARAMS` values (the user may change them while running).
- `META` and `PARAMS` must be plain literals (no expressions or function calls).
- Keep state in `sdk.state` (a dict that persists between frames), not in module globals.

## Rules (enforced by the validator; violations are rejected)
- Imports allowed: the root modules `math`, `random`, `colorsys`, `numpy` only.
  Safe explicit exports such as `from math import sin` are accepted; dotted module
  imports, wildcard imports and aliased imports of forbidden exports are rejected.
  Prefer the `sdk` helpers.
- Not allowed: file/network access, `open`, `eval`/`exec`/`compile`, `getattr`/`setattr`,
  `globals`/`vars`, any attribute starting with `_`, async code.
- `render` must return exactly `n` pixels with finite values; out-of-range values are clamped.
- Numeric `PARAMS` defaults and runtime updates must be finite. Invalid parameter
  updates are rejected together, without partially changing the active settings.
- Performance budget: **average under 10 ms per frame** on the controller (a 4-core ARM board,
  about 7x slower than a desktop: a desktop `lights sim` average of 1 ms is ~7 ms on the Pi). Simple per-pixel Python loops over 100 pixels are fine.
  Avoid nested loops over all pixel pairs; use numpy for heavy math.

The worker is a separate process under the daemon's OS user with a memory limit
and restricted Python interfaces. It is not an OS filesystem/network jail for
hostile Python. Visitor briefs remain untrusted descriptions; validate generated
code rather than executing code supplied in a visitor request.
- Must not raise. Exceptions or frames slower than 250 ms count as strikes; after 3 strikes the
  animation is marked broken and the previous animation is restored.

## SDK reference (`sdk.*`)

### Color (colors are `(r, g, b)` tuples of ints)
| Function | Description |
|---|---|
| `hsv(h, s=1, v=1)` | Hue 0..1 (wraps), saturation 0..1, value 0..1 |
| `rgb(r, g, b)` | Clamp any numbers into a valid color |
| `scale(c, k)` | Multiply brightness by k |
| `blend(a, b, t)` | Mix: t=0 gives a, t=1 gives b |
| `add(a, b)` | Additive mix (saturates at 255) |
| `palette(name, x, wrap=True)` | Sample a palette at x in 0..1. Names: `rainbow`, `fire`, `ocean`, `forest`, `party`, `warm`, `ice` (list in `sdk.PALETTES`) |
| `gamma(c, g=2.2)` | Perceptual correction for smooth dim fades |
| `kelvin(temp)` | White at a color temperature (2700 warm … 6500 daylight … 9000 cool) |
| `BLACK`, `WHITE` | Constants |

### Shape and motion (values in 0..1 unless noted)
| Function | Description |
|---|---|
| `wave(x, freq=1, phase=0)` | Smooth sine wave, x and phase measured in cycles |
| `triangle(x)`, `saw(x)`, `pulse(x, width=0.5)` | Periodic shapes over one cycle of x |
| `ease_in(t)`, `ease_out(t)`, `ease_in_out(t)` | Easing curves |
| `lerp(a, b, t)`, `clamp(v, lo=0, hi=1)` | Math helpers |
| `noise(x, y=0)` | Smooth 2D value noise; use `noise(i * 0.1, t)` for organic motion |
| `gradient(n, c1, c2)` | n pixels fading from c1 to c2 |
| `mirror(pixels)` | Reflect the first half onto the second (symmetric effects) |
| `Trail(n)` | Fading buffer: `.fade(keep)`, `.set(i, c)`, `.add(i, c)`, `.pixels()`. Comets, sparks, afterglow |
| `rand(seed=None)` | Private `random.Random`; seed it for repeatable patterns |
| `sparkle(n, rate, rng=None)` | Pixel indices to spark this frame; rate = expected sparks per frame |
| `math`, `np` | The `math` and `numpy` modules |

### Frame info
`sdk.n` (pixel count), `sdk.frame` (frame counter), `sdk.state` (persistent dict).

### Independent named branches

`sdk.branches` maps names to branch views. `sdk.branch(name)` retrieves one.
Each has `name`, `n`, `offset`, `slice`, global `indices`, local normalized `u`
(0..1), and its own persistent `state`. `sdk.canvas()` creates a blank frame.
`branch.view(frame)` is a writable local view; `branch.paint(frame, pixels)`
accepts one RGB color or exactly `(branch.n, 3)` pixels. All branches share the
same `t`, `dt`, frame and audio clock, while their patterns, phases, palettes
and state can differ. Wiring reversal is handled after rendering.

```python
def render(t, dt, n, sdk, params):
    out = sdk.canvas()
    left = sdk.branch("left")
    right = sdk.branch("right")
    left.paint(out, [sdk.hsv(x + t * .03) for x in left.u])
    right.paint(out, [sdk.hsv(.08, 1, .5 + .5 * sdk.math.sin(t + x * 12))
                      for x in right.u])
    return out
```

That example needs a `left`/`right` layout. For a portable design, iterate
`sdk.branches.values()` as `animations/branch_counterpoint.py` does. Existing
animations returning a flat `(n, 3)` array remain valid.

### Audio (`sdk.audio`), live from a microphone
Always safe to read. With no microphone, everything is 0/False and `active` is False, so
audio animations should still look good in silence (e.g. a gentle idle glow).

| Field | Description |
|---|---|
| `level` | Overall loudness 0..1 (auto-gain normalized to the room) |
| `bands` | List of 8 frequency bands 0..1, low → high (about 40 Hz … 16 kHz, log-spaced) |
| `bass`, `mid`, `treble` | Band groups 0..1 |
| `beat` | True on the single frame right after a detected beat |
| `onset` | True on the frame after any transient (drum hit, note attack) |
| `beat_phase` | 0..1 progress from the last beat toward the next expected one |
| `bpm` | Estimated tempo (0 if unknown) |
| `active` | True when an audio source is running |

Beat-sync patterns:
- Flash on the beat and decay: on `beat` set `sdk.state["p"] = 1`; each frame multiply it by
  `math.exp(-decay * dt)`.
- Move in time with the music: use `beat_phase` as the animation clock (e.g. a bounce position).
- Map loudness to size or brightness: `level` or `bass`. Map spectrum to space: `bands[i]`.

## Examples
See `animations/` (all validated): `rainbow`, `chase`, `breathe`, `white`, `fire`, `ocean`,
`twinkle`, `beat_pulse` (audio), `spectrum_bars` (audio).

```python
META = {"name": "beat_pulse", "audio": True,
        "description": "Flashes outward from the center on every beat"}
PARAMS = {"decay": 6.0, "hue_step": 0.11}


def setup(sdk):
    sdk.state.update(hue=0.0, pulse=0.0, radius=0.0)


def render(t, dt, n, sdk, params):
    st, a = sdk.state, sdk.audio
    if a.beat:
        st["pulse"], st["radius"] = 1.0, 0.0
        st["hue"] = (st["hue"] + params["hue_step"]) % 1.0
    st["pulse"] *= sdk.math.exp(-params["decay"] * dt)
    st["radius"] = min(1.0, st["radius"] + dt * 2.5)
    center = (n - 1) / 2
    out = []
    for i in range(n):
        d = abs(i - center) / center
        ring = sdk.clamp(1 - abs(d - st["radius"]) * 5)
        glow = 0.12 + 0.5 * a.bass
        v = sdk.clamp(max(ring * st["pulse"], glow * (1 - d * 0.6)))
        out.append(sdk.hsv(st["hue"] + d * 0.08, 1.0, v))
    return out
```

## Workflow

### Independent visual scores with composed music

For a scored piece, author the visual work as its own `render` program: scenes,
motifs, spatial motion, texture, development, and deliberate rests. Use the music's
tempo, meter, phrasing, harmonic character, and larger structure as context.
Note-to-pixel projections are useful diagnostics, not the default artistic model.

The two scores share a transport clock, not a mandatory sequence of events.
Visual cues may anticipate phrases, answer late, land on offbeats, use cross-rhythms,
or deliberately drift against a musical phrase before resolving. Give each offset
an expressive purpose; do not simply add random flashes or delay every note.

Choose the rhythmic relationship to fit the music and the creative vision.
Tight attack synchronization, clear beat gestures, syncopation, delayed responses,
sustained cross-rhythm and loose independent motion are all expressive choices.
There is no universal requirement to return to the beat within a bar or two.
Sharing a clock and BPM is not sufficient to establish musical intent: review
the combined audio/video against the relationship actually being composed, and
distinguish deliberate offsets from unintended output latency.

Optional plain-literal `MUSICAL_CONTEXT` and `LIGHT_SCORE` assignments document the
tempo/meter and independent scene cues. These are authoring metadata: the animation
interprets its own cues. `tools/music_rescore.py` renders this program against an
existing bundle, preserves the audio/sample bytes, and stores the visual score's
provenance. No audio synthesis is needed to change choreography.

Example: `animations/christmas_reverie.py` pairs the existing cello quartet with
candles, snowfall, traveling garlands, lanterns, and a returning star. The lanterns
have three visual pulses against two dotted musical beats, while the closing star
arrives a dotted beat after the final chord. There is no MIDI-note lookup.

### Animation commands

```
lights sim my_anim.py --image /tmp/my_anim.png   # local: validate + render with synthetic 120 BPM audio
lights push my_anim.py --activate                # validate on the controller, save, hot-swap in
lights params speed=2                            # tweak live
lights list | lights status | lights play rainbow
```
HTTP API (bearer token): see `lightsd/api.py`. The future cloud app calls `POST /api/animations`
with `{"code": ..., "activate": true}` and gets the same validation report back.
