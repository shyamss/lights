# Craft notes for light-strip animations

Lessons from what the owner liked and corrected. 100 pixels in a line, viewed in a room:
legibility matters alongside variety in color, edge character, flow and texture.

## What reads well
- **Dark backgrounds.** Light on black, or a very dim tinted backdrop. When asked for "darker", go near
  black (night/background ~0.3 of the first draft); "black" means zero.
- **Varied edge character.** Crisp motion and distinct silhouettes are useful, but
  overusing hard blocks makes every passage look alike. Pair articulated gestures
  with continuous color fields, gradients, waves, interference and fading trails
  when the music calls for them. Preserve contrast without making everything blocky.
  Pixel coverage still helps when a genuinely hard edge is intended:
  `cover = clip(min(idx+1, hi) - max(idx, lo), 0, 1)`.
- **Contrast in organic effects.** Fire/water need dark gaps between bright tongues/crests:
  `tongues = clip(wave * 1.7 + 0.5, 0, 1) ** 1.5`. A uniform orange or amber reads as flat.
- **Wavelengths that fit the strip.** 2-4 visible crests at a time (k ≈ 0.1-0.4 rad/px); k ≈ 0.05 is one blob.
- **Authored tails.** Short tails preserve articulation; longer tapered fades can
  carry legato phrases. Choose length and decay musically, preserving head/tail
  depth and dark space instead of treating all softness as unwanted blur.
- **Not too chaotic.** A few elements (1 runner, 5 bricks, 7 fireflies). Cap spawn counts.
- **Colour.** Avoid pure orange (255,90,0) - it looks red on WS2811; use (255,130,0). Tone pure white down
  (~150) next to saturated colours. Gradual hue drift (one cycle per ~30 s) was liked.
- Midnight Aurora feedback (2026-12-02): fixed blue/violet schemes felt uninspiring.
  The owner requested richer, more varied palettes and controlled random color
  variation for surprise and discovery. Preserve musical timing and spatial
  choreography while developing intentional warm/cool relationships and smooth
  color evolution; avoid independent per-frame random flicker.

## Music response

- Owner clarification (2026-12-02): whole-string activations and movement patterns
  are useful visual elements when appropriate. Use broad illumination, sweeps and
  traveling patterns alongside sparse shapes and negative space; the Sugar Plum
  feedback is not a ban on illuminating the whole string.
- With composed music, write a separate visual score: motifs, scenes, development,
  visual rests, and expressive motion. The owner praised the cello quartet's music
  but rejected four fixed note/color lamps as unimaginative. Sharing a rhythm and
  theme does not require matching attacks: anticipate phrases, answer late, use
  syncopation or cross-rhythm, and resolve at meaningful structural points. Preserve
  approved audio when revising the visuals; use `tools/music_rescore.py`.
- Choose the rhythmic relationship to fit the music and overall creative vision.
  The owner loved Sugar Plum's tight response, and also explicitly values looseness
  and syncopation when they suit the piece. Exact attacks, delayed answers, sustained
  cross-rhythm and independent motion are available choices; no universal beat
  anchor or return-within-a-bar rule applies. Verify the chosen relationship while
  preserving meaningful spatial patterns.
- `sdk.audio.beat` fires once per beat (madmom tracker); `onset` on any transient; `bass/mid/treble`, `level`.
- Loose responses feel musical: beats add to a target, the visual eases toward it, then decays
  (`target += 0.45` per beat, `*= exp(-dt*1.4)`, follow at `dt*3`).
- Snappy responses: change direction/speed on each beat with a quick ease (`v += (want-v)*min(1, dt*12)`).
- For a live audio animation, an intentional idle self-pulse can keep it alive
  without input. Scored compositions must retain authored rests and clearing
  pauses rather than substituting an idle pulse:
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

## Owner composition feedback (2026-12-03)

Keep the strong beat synchronization, crisp musical motion, contrasting movement
and use of the whole string. The owner also explicitly praised matching the light
pattern tempo and energy to the musical tempo and mood; preserve that fit when
expanding the visual vocabulary. Expand the visual vocabulary beyond streamers,
slides, flashing and twinkling. Color shifts, waves, interference, evolving fields
and streamers with genuinely fading trails are expressive material too. Distinct
patterns become repetitive when everything is crisp and blocky. Contrast edge
character, continuity, density and decay across musical passages.

Compose color as a developing musical voice: change hue relationships with motifs,
phrases, harmony, register and returning themes, not just once at scene boundaries.
Give color motion intent while preserving a coherent palette and timing. The
Carol's cyan/magenta pairing was rejected as cheap synthwave; that feedback is
specific to this piece, not a universal ban on either color. The later owner
feedback explicitly supersedes the narrow green/gold/bronze restriction: use
colors boldly and freely, with expressive musical purpose and clear progression
across the piece. The problem was an uninspired dominant cyan/magenta pairing,
not use of the full color range. Approval of precise synchronization is not
approval of a narrow animation vocabulary or a fixed palette.

### Color expression follow-up

The owner strongly approved Living Glass's motion, but still found color variation
limited and uninteresting. Preserve that motion, timing and tempo/mood relationship.
For its color revision, prioritize substantial hue and warm/cool changes, richer
palette relationships, musically grounded motif transformation and a clear color
arc through the whole piece. Be bold; do not interpret earlier palette criticism
as a permanent color prohibition or reduce innovation to small green/gold shifts.
Avoid a static default rainbow or arbitrary cycling: show why the musical mood
changes the color, and let returning themes have transformed colors.
