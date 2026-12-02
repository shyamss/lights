# Craft notes for light-strip animations

Lessons from what the owner liked and corrected. 100 pixels in a line, viewed in a room: bold and legible
beats subtle and busy.

## What reads well
- **Dark backgrounds.** Light on black, or a very dim tinted backdrop. When asked for "darker", go near
  black (night/background ~0.3 of the first draft); "black" means zero.
- **Distinct, crisp shapes.** Hard-edged blocks/runners with exact pixel coverage move smoothly without blur:
  `cover = clip(min(idx+1, hi) - max(idx, lo), 0, 1)`. Gaussian blobs everywhere look fuzzy and washed out.
- **Contrast in organic effects.** Fire/water need dark gaps between bright tongues/crests:
  `tongues = clip(wave * 1.7 + 0.5, 0, 1) ** 1.5`. A uniform orange or amber reads as flat.
- **Wavelengths that fit the strip.** 2-4 visible crests at a time (k ≈ 0.1-0.4 rad/px); k ≈ 0.05 is one blob.
- **Short tails.** Trails of 0.1-0.35 s; long trails smear into a haze.
- **Not too chaotic.** A few elements (1 runner, 5 bricks, 7 fireflies). Cap spawn counts.
- **Colour.** Avoid pure orange (255,90,0) - it looks red on WS2811; use (255,130,0). Tone pure white down
  (~150) next to saturated colours. Gradual hue drift (one cycle per ~30 s) was liked.

## Music response
- `sdk.audio.beat` fires once per beat (madmom tracker); `onset` on any transient; `bass/mid/treble`, `level`.
- Loose responses feel musical: beats add to a target, the visual eases toward it, then decays
  (`target += 0.45` per beat, `*= exp(-dt*1.4)`, follow at `dt*3`).
- Snappy responses: change direction/speed on each beat with a quick ease (`v += (want-v)*min(1, dt*12)`).
- Always handle silence with a self pulse so the design keeps living:
  ```python
  if a.active and a.level > 0.02:
      beat = a.beat
  else:
      st["self_beat"] += dt * 2.0          # 120 BPM
      beat = st["self_beat"] >= 1
      st["self_beat"] %= 1
  ```
- Non-audio designs (`"audio": False`) are fine when the prompt is about a mood or scene.

## Performance
- Vectorise with numpy over `idx = np.arange(n)`; per-pixel Python loops calling `sdk.noise` cost ~6 ms on the Pi.
- Palette lookups: `np.interp(level, stops, colors[:, c])` per channel.
- Keep per-instance state in `sdk.state` (set up in `setup`), RNG via `np.random.default_rng(seed)` or `sdk.rand(seed)`.

## Reference designs in `animations/`
Explicitly praised: christmas ("beautiful" - multi-act scenes with crossfades), beat_blocks ("great" - beats
against black), twilight_veranda ("looks good" - calm gradient scene, lit cloud wisps, bird silhouette as a dark gap). Shaped by feedback: psychedelia -> bricks (fuzzy field was rejected), beat_runner and
barber_pole (asked for simpler), clair_de_lune (darker backdrop, neon butterfly).
