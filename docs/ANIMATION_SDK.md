# Animation SDK

How to write an animation for the lights. This file is the single source of truth for both
humans and LLMs: give it verbatim as the system prompt when generating animations from a prompt.

## The rig
- One strip of **100 RGB pixels** (two 50-pixel WS2811 strings chained). Index 0 is the start
  of the strip, 99 the far end. Frames run at **60 fps**.
- Output values are 0–255 per channel. The firmware caps global brightness (80/255) and total
  current, so always design at full range; don't pre-dim for safety.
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
- Imports allowed: `math`, `random`, `colorsys`, `numpy` only. Prefer the `sdk` helpers.
- Not allowed: file/network access, `open`, `eval`/`exec`/`compile`, `getattr`/`setattr`,
  `globals`/`vars`, any attribute starting with `_`, async code.
- `render` must return exactly `n` pixels with finite values; out-of-range values are clamped.
- Performance budget: **average under 10 ms per frame** on the controller (a 4-core ARM board,
  about 7x slower than a desktop: a desktop `lights sim` average of 1 ms is ~7 ms on the Pi). Simple per-pixel Python loops over 100 pixels are fine.
  Avoid nested loops over all pixel pairs; use numpy for heavy math.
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
```
lights sim my_anim.py --image /tmp/my_anim.png   # local: validate + render with synthetic 120 BPM audio
lights push my_anim.py --activate                # validate on the controller, save, hot-swap in
lights params speed=2                            # tweak live
lights list | lights status | lights play rainbow
```
HTTP API (bearer token): see `lightsd/api.py`. The future cloud app calls `POST /api/animations`
with `{"code": ..., "activate": true}` and gets the same validation report back.
