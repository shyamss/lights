# Carol of the Bells — The Emerald Cathedral

Commission: a cinematic, mesmerising arrangement with particular attention to color.
Final bundle/animation: `carol_bells_emerald`. 132 quarter notes/minute, 3/4,
D minor, 112 bars, 158.727 seconds including a six-second resonance tail.
1,715 MIDI note events; FluidSynth with an explicit external GeneralUser GS font.
This is an instrumental arrangement and development of Leontovych's Shchedryk
motif, not a complete transcription. Source and interval/rhythm reference:
`music/scores/shchedryk/ATTRIBUTION.md`.

## Musical and visual form

| Bars | Musical evidence | Visual score and color |
| --- | --- | --- |
| 0–8 | Low celesta four-note figure, sparse harp; held strings enter at 4 | Separated gold traveler winds through emerald arch fragments; dark background |
| 8–24 | Higher celesta, bass foundations; independent cello line enters at 16 | Nested turning mechanisms, gold traveler, garnet counterflow; bass opens gates |
| 24–40 | Violin upper development, celesta inner ostinato, horn answers | Three peacock and garnet ribbons; local gold windows on harmonic arrivals |
| 40–56 | Horn, violin, cello and inner ostinato withdraw; low celesta and spaced harp | Jade pendulums in dark rose space, late harp petals; sustained independent motion |
| 56–72 | Returning motif and continuous crescendo; horns and timpani enter at 64 | Staggered gold/emerald vaults widen with the orchestration; garnet traveler |
| 72–96 | Broadest strings and violin, horns answer, deep bells each four bars | Emerald/gold waves, moving garnet crowns, champagne coronas only at deep bells; traveling dark slits |
| 96–112 | Texture thins, every fourth melodic bar breathes; D-minor chord at bar 111 | Two departing ribbons drain during phrase breaks; five champagne/jade stars gather on the final chord, fade to black |

The Dm/C/Bbmaj7/A progression includes G minor excursions. Nearest-voiced
inner strings avoid root-position planing; cello has its own approach notes.
The celesta preserves the four-note identity under the soaring violin. Harp
six-eighth figures reverse their contour across phrases and leave breathing room.
Horn is an answering voice, not a continuous brass pad. Timpani is restrained.
The master is globally scaled to peak .44 with no per-section gain flattening;
RMS rises from .021 to .086 at the main return and settles to .030 at the close.
A 32 Hz high-pass removes rumble; sparse stereo reflections retain articulation.

## Color and motion decisions

Palette stops use intentional RGB values for this WS2811 installation. Gold uses
sufficient green to read amber/gold rather than red. The palette transforms over
nine beats at each passage; scene shapes dissolve over three beats while both
continue moving. Emerald, peacock teal, garnet and antique gold rotate their roles;
colors do not reserve instrument regions or individual notes. Champagne is a
small low-intensity accent at structural peaks. Maximum compositing limits
additive bleaching. Dark backgrounds and gaps retain saturated silhouettes.

The four-note rhythm advances spatial travelers; a corrected cumulative cue count
includes the five-note bars in the upper development. Heads ease between attack
positions, with directional tapered tails. Broad final-return waves have moving
black apertures. Tests compare shapes after brightness normalization, phrase-wide
coverage, tail taper, actual melodic rhythm, final chord, palette interpolation,
scene blending, and 20-/100-pixel behavior. No live microphone response is required;
the optional celesta overlay bank is present, and the existing mic selection is preserved.

## Reproduction and review

```
.venv/bin/python tools/carol_bells.py --soundfont /absolute/path/GeneralUser-GS.sf2
.venv/bin/python -m pytest tests/test_carol_bells.py tests/test_music_bundle.py tests/test_visual_score.py -q
./lights sim animations/carol_bells_emerald.py --seconds 159 --fps 15 --image music/out/carol_bells_emerald_timeline.png
```

Final visual refinement used `music_rescore.py` over the initial
`music/out/carol_bells_cinematic` draft. Its audio and three response WAVs are
byte-identical. Final artifacts: `music/out/carol_bells_emerald.zip`,
`music/out/carol_bells_emerald_preview.mp4`, and timeline PNG.
The build script reproduces the final arrangement and visual score directly.
Use a fresh output name for further revisions; installed bundles are immutable.

## Cathedral palette revision

Owner feedback: the magenta/cyan passages read as cheap synthwave rather than an
emerald cathedral. Final color revision: `carol_bells_cathedral`.

Replaced every palette stop with green-led emerald/malachite, antique gold,
bronze and small candlelight highlights. The green's blue channel stays below
one-third of green; no passage moves toward cyan, rose or magenta. Warm shades
keep enough green for this strip's amber response. The quiet middle darkens to
malachite and bronze; the full return opens into richer emerald and antique gold.
The final stars use candlelight rather than cool champagne.

Crossings now select the brighter layer's complete RGB color instead of taking
independent per-channel maxima. This preserves the authored hue when shapes
intersect. The attack clock, moving geometry, tails, rests, scene boundaries and
three-beat transitions are retained. No audio is synthesized: the backdrop and
all three celesta response WAVs are copied and verified byte-for-byte by
`music_rescore.py`. The original arrangement and bundle remain available.

```
.venv/bin/python tools/music_rescore.py --bundle music/out/carol_bells_emerald --animation animations/carol_bells_cathedral.py --out music/out/carol_bells_cathedral --preview-volume 1
.venv/bin/python -m pytest tests/test_carol_cathedral.py tests/test_carol_bells.py -q
```

Review covers the full timeline and color gamut throughout all passages, spatial
support at 20/100 pixels, unchanged attack positions and color preservation at
crossings. Preview: `music/out/carol_bells_cathedral_preview.mp4`.

## Living Glass: expressive texture and color development

Owner praised synchronization, crisp musical movement, variation, whole-string
use, and matching the light pattern tempo and mood to the musical tempo and mood.
Owner asked for a wider vocabulary than streamers, slides, flashes and twinkles,
less uniformly blocky treatment, and colors that develop with musical motifs.
This feedback is also retained in the craft reference for future compositions.

New immutable revision: `carol_bells_living_glass`. Audio is copied without
resynthesis from `carol_bells_cathedral`. The same attack clock and cumulative
four-/five-note cue counts govern motion; section boundaries and phrase rests
remain. Actual lead cues are extracted from the arrangement's approved note list,
selecting violin for the soaring passages and celesta elsewhere. Their pitch
contour changes phrase-wide color relationships, not note/pixel locations.

The visual form now uses a feathered opening field with crisp foreground notes,
standing-wave resonance, broad violin color tides with decaying afterimages,
slow interference fringes in the suspended middle, curved refracted fans in the
build, and layered harmonic waves with bell ripples at the main return. The
farewell drains through the existing phrase breaks. Narrow articulated accents
coexist with continuous tones, variable edges and gradual fades.

The arrangement's two-bar harmonic cycle drives an emerald/olive/gold/bronze
palette cycle; individual melody figures modify warmth over a 0.32-beat easing
interval. Recurring music reuses and develops these colors. This preserves the
cathedral's color identity while adding motion within its palette. Broad gradient
fields carry spatial color development. Layer crossings blend only locally near
equal brightness, retaining color depth without additive white clipping.

Review: full light timeline shows spatial resonance, evolving interference,
legato afterimages, expanding fans, and distinct dense/quiet passages. Tests verify
cue provenance against the actual composition, identical attack clock, preserved
section durations, shape changes after intensity normalization, intermediate light
levels in fluid fields, changing color inside one harmony, phrase clearing,
20/100-pixel validity and the warm/green gamut throughout.

```
.venv/bin/python -m pytest tests/test_carol_living_glass.py -q
.venv/bin/python tools/music_rescore.py --bundle music/out/carol_bells_cathedral --animation animations/carol_bells_living_glass.py --out music/out/carol_bells_living_glass --preview-volume 1
```

Preview: `music/out/carol_bells_living_glass_preview.mp4`.

## Chromatic revision: color as a developing musical voice

Owner strongly approved Living Glass's motion but found its color variation
limited and uninteresting. New direction: be bold and use colors freely, express
the musical mood through color, and show variation across the piece. This
supersedes the earlier narrow green/gold/bronze restriction; the objection to an
uninspired cyan/magenta pairing is not a prohibition on exploring those colors.
The broader permission and motion approval are recorded in the craft reference.

Final revision: `carol_bells_color_journey`. Its `motion_render` is the approved Living
Glass renderer. A separate chromatic treatment preserves its per-pixel maximum
channel value exactly, including every attack, dark gap, fade, wave, afterimage,
phrase rest and ending. All audio remains byte-identical. The preserved internal
palette is an intensity/role reference; it does not restrict the displayed gamut.

Nineteen authored color settings follow actual structural points: low/high celesta
opening, bass/cello accumulation, upper violin entrances and runs, suspended
middle, crescendo, three returning violin phrases, farewell and final chord.
The color arc moves from candlelit blue through emerald/copper/ruby, coral and
ultramarine, opal, indigo and muted sea-glass, scarlet tension, ruby/emerald,
cobalt fire, violet/saffron/peridot, then receding azure and pearl/ember.
Recurring music is recolored rather than assigned the same palette each time.

Each setting contains three chromatic voices. Existing field/highlight/trail roles
and a slow spatial color drift distribute them through the approved shapes.
Actual lead cues inflect hue and chroma with 0.32-beat easing. Octave doublings are
treated as one color onset so their duplicate timestamps do not cause abrupt
color changes. The original motion cue handling is preserved.

Hue interpolation uses OKLCH with a bounded shortest-angle route and preserves
chroma through complementary transitions, avoiding the grey/brown midpoints of
straight RGB blending. Palette changes develop over three beats. Conversion
normalizes output chromaticity separately from the original intensity envelope;
no firmware brightness or audio settings change. Colors are deliberately broader
than the earlier cathedral scheme, including blues, reds, purples and yellow-greens.

Checks: exact per-pixel intensity preservation over both 20- and 100-pixel timelines;
all six HSV hue sectors represented at meaningful saturation and brightness;
clearly different color settings on repeated high-violin phrases; continuous RGB
transitions across palette boundaries; finite frames and retained chroma during
opposed-hue interpolation. Full timeline reviewed before deployment. Review
cannot establish physical LED color fidelity; the owner's room feedback remains
important for the perceptual result.

```
.venv/bin/python -m pytest tests/test_carol_chromatic.py -q
.venv/bin/python tools/music_rescore.py --bundle music/out/carol_bells_living_glass --animation animations/carol_bells_color_journey.py --out music/out/carol_bells_color_journey --preview-volume 1
```

Preview: `music/out/carol_bells_color_journey_preview.mp4`.

Runtime cue lookups use binary search over the literal score rather than repeatedly
allocating arrays. The controller validates the final animation at 5.512 ms average
(6.846 ms maximum) across 180 frames, within its 10 ms live-animation budget. The
optimization is checked against the original color renderer for identical RGB
output across the sampled complete timeline. Bundle playback uses pre-rendered
frames, and the installed animation also passes live-render validation.
