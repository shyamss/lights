# Musical and visual composition

## Read the right project sources

Project paths below are relative to the Lights checkout.

- `docs/ANIMATION_SDK.md`: animation contract, helpers, sandbox and performance limits,
  and independent visual-score authoring. Read before creating an animation.
- `docs/MUSIC_PLAYER.md`: bundle format, shared transport, authoring tools and limits.
- `.claude/skills/lights-requests/references/craft.md`: the owner's visual feedback.
- `animations/christmas.py`, `twilight_veranda.py`, `clair_de_lune.py`: narrative,
  atmosphere and spatial motion that were lost in the first note projection.
- `animations/christmas_reverie.py`: an independent cue score in dialogue with music.
- `animations/snow_bells_beat_sync.py`: preserves independent motion with thematic
  gestures on every quarter beat and stronger downbeats.
- `docs/SUGAR_PLUM_CHOREOGRAPHY.md`: an accepted example of analyzing the actual
  score and assigning contrasting spatial behavior to its passages.
- `animations/sugar_plum_fairy_theatre.py` and `tests/test_sugar_plum_theatre.py`:
  accepted chases, streamers, staircases, clearing pauses and chord blooms, with
  checks for real movement and negative space. Use the method, not its scene list.
- `docs/CAROL_BELLS_COMPOSITION.md`, `animations/carol_bells_living_glass.py`,
  `animations/carol_bells_color_journey.py`, and `tests/test_carol_chromatic.py`:
  approved fluid motion and a separate expressive color treatment preserving its
  intensity envelope. Study the separation and musical development, not the
  particular palettes or number of color cues.
- `tools/music_build.py`: reusable MIDI, synthesis, effects and preview helpers;
  its default composition is specifically Quiet Hours.
- `tools/christmas_cello.py`: a particular four-cello Silent Night arrangement.
  Its generated four-region light projection is the rejected diagnostic, not a
  general visual template or a universal music generator.

Use examples to understand capabilities, not to substitute their tunes and scenes
for the requested composition.

## Analyze the musical form

For existing music, analyze the approved score before choosing patterns. For new
music, plan the musical and visual forms together, then reconcile the choreography
with the final notes and performance timings. Use the actual arrangement or
bundle's score data when available; a title, genre, nominal BPM or evenly divided
timeline cannot establish its passages.

Identify instrument entrances, recurring motifs, register changes, staccato and
held passages, chord figures, note density and subdivisions, runs, rests and the
cadence. Distinguish a lead-instrument pause from silence in the whole ensemble.
Account for pickups, repeats, tempo changes and the chosen beat unit. Reverb tails
are decays of existing events, not new attacks to choreograph as new notes.
When deriving color or movement cues, group simultaneous octave doublings/chords
as appropriate. A duplicated timestamp is not a new earlier/later melodic event;
use the preceding distinct onset for an intended continuous transition.

Build a compact passage map: timing, musical evidence, spatial behavior, intended
timing relationship, and what holds, clears or changes at the boundary. This may be working
notes; create a separate document when it helps review a substantial composition.
Use the piece's real larger form and its meaningful internal changes. A short
single dance can have several contrasting passages without being several formal
movements. Do not force a fixed number of scenes onto every commission.

## Compose a spatial score

Choose a coherent vocabulary of musical motifs and visual metaphors with room to develop.
Express the relationship at the scale appropriate to the brief: a phrase may
open a vista, a visual journey may anticipate a harmonic turn, or a texture may
linger through an instrumental rest. A scene need not change on every section
boundary. Avoid arbitrary unrelated effects that merely happen at the same tempo.

Give each passage a spatial identity appropriate to its musical texture. Develop
travel, direction, scale, density, edge character, continuity, decay and negative
space. Crisp motion does not require uniformly crisp or blocky shapes. Color
fields, gradients, traveling and standing waves, interference, refraction and
fading afterimages can coexist with articulated heads, gates and held poses.
Avoid solving every passage with another streamer, slide, flash or twinkle.
These are expressive options, not a checklist of effects. Returning music can
bring back recognizable motion with a changed scale, texture or color setting.

Treat the string as a stage used over time. A chase should reach different parts
of it; streamers need visible heads and tapered tails; neighboring shapes need
enough separation to read. Full-string use can mean traversing the entire string
over a phrase, with dark areas between bright elements. Keeping every pixel lit
can flatten the contrast that makes motion visible. A sparse frame is meaningful
when it belongs to a journey or a musical rest, rather than leaving most of the
string unused throughout the piece.

Compose releases as carefully as attacks. A melody pause can drain its streamer,
briefly freeze the last pose, or expose a dark corridor while bass footlights
continue. A held chord can support a held staircase or an independent journey.
Do not fill every rest with unrelated sparkle. Let dense and quiet passages have
different visual densities. Choose landings, lingering gestures or departures
according to the musical phrase and the piece's creative vision.

Match the visual movement's pace, weight and energy to the musical tempo and
mood, including changes in density, register and orchestration. The owner praised
this relationship as well as synchronization and whole-string use. Preserve it
when expanding textures; softness need not mean sluggish motion, and excitement
need not mean global flashing. Longer trails can express legato when their taper,
decay and separation retain depth; short tails are not a universal limit.

## Compose a color score

Give color a musical arc, not merely a palette attached to each scene. Plan how
hue, saturation, warm/cool tension, contrast and luminous accents express the
opening, accumulation, suspension, return and closure actually present in the
music. Develop colors within phrases and transform them on recurring themes.
Harmony, melodic contour, register and instrumental entrances can influence
phrase-wide color relationships without assigning notes or instruments fixed
pixels or colors. Use the full color range boldly when the brief permits it.

The owner found the first Carol's dominant cyan/magenta pairing uninspired, then
found the green/gold restriction too limited. The latest instruction is to use
colors freely and inventively. Neither criticism creates a permanent color ban.
Approval of Living Glass's motion did not imply approval of its narrow palette.
Use earlier feedback in context and preserve the aspects actually approved.

Choose meaningful relationships and transitions: a saturated color can oppose
a softer field; a returning phrase can have a new warm/cool balance; a climax can
resolve earlier color tension. Avoid arbitrary hue cycling or a default rainbow.
A useful passage map includes color mood, its musical evidence, transitions and
what changes on recurrence. It need not prescribe a fixed number of palettes.

Treat interpolation and compositing as artistic choices. Straight RGB blending
between complements can produce grey/brown; additive or per-channel maximum
mixing can bleach or invent colors at crossings. Consider whole-color layering,
bounded blends or perceptual hue/chroma interpolation such as OKLCH when they
serve the intended effect. Account for hue wrapping, gamut, saturation and accent
headroom. These are options, not a required color model. Inspect the actual
transitions; a mathematically broad gamut can still look repetitive or garish.

Review color independently across the full timeline and contrasting excerpts:
does it develop perceptibly, express the passage, transform returning motifs and
retain depth on the installed LEDs? Hue coverage and continuity checks support
this judgment but do not prove taste, mood or physical color fidelity. Ask for
room feedback without claiming to have seen the tree.

## Choreograph the musical connection

Keep spatial composition independent of fixed pitch-to-pixel assignments, while
making deliberate use of written events. Exact attack timing and melodic contour
can launch or steer a moving motif without turning the display into a note chart.
Choose the degree of coupling deliberately. When the brief calls for tight
response, use the actual score's event times for launches, arrivals, steps, gates
and holds. For a looser interpretation, use phrasing, harmonic changes, thematic
recurrence, sustained counter-rhythm or free motion to carry the relationship.

Vary what an event changes. A fast run can advance a comet's position, an ascent
can open a fan, a repeated figure can step a block, and a chord can bloom broadly.
Preserve the responsive connection the owner likes while avoiding a display whose
only response is multiplying brightness. When many notes arrive quickly, let them
drive local motion or texture rather than making every attack a global flash.
Identify actual simultaneous harmony before calling an accent a chord response;
choose bloom spacing and scope to suit the tempo and musical weight.

Rhythmic precision is a compositional choice. A dance track may benefit from
strong beat landings, while a floating passage may call for delayed answers,
syncopation, drifting motion or an extended independent visual line. Even within
one piece, a tightly coupled passage can open into looseness, or independent
layers can converge at an expressive moment. Neither approach has a prescribed
duration or obligation to return to a downbeat. Let the music, brief and overall
creative vision determine the balance.

For each passage, know the intended timing relationship and review it in the
combined preview. Where a beat connection is wanted, identify the perceived pulse
for the meter and its visible gesture. Where loose phrasing or counter-rhythm is
wanted, inspect its musical effect and any planned meeting or release. A shared
BPM alone does not establish an expressive relationship. Test exact onsets only
where exact coincidence is intended; do not let a universal synchronization test
erase deliberate anticipation, delay or independence.

A useful authoring note names the intent of each interaction, for example:

| Musical context | Independent visual action | Relationship |
| --- | --- | --- |
| Staccato opening | Separated steps advance through the stage | Attacks change position; gaps preserve articulation |
| Melody and its pauses | A note-led chase pulls a tail, freezes briefly, then clears | Follow phrasing while accompaniment keeps a local pulse |
| Long held phrase | A pose holds, or a streamer journeys across the whole strip | Sustain has intentional spatial behavior |
| Rapid run | Heads advance through a braid or ricochet with persistent tails | Fast notes produce motion instead of global flashing |
| Repeated motif | A recognizable visual figure returns transformed | Thematic recurrence |
| Dotted pulse | A 3:2 figure weaves across the musical pulse | Sustained cross-rhythm or a chosen point of convergence |
| Floating passage | An independent visual line lingers across several musical phrases | Deliberate looseness and thematic harmony |
| Closing chord | A synchronized arrival, delayed answer or continuing motion | The chosen resolution or open ending |

These are examples, not required scenes or a fixed number of movements. In a
different theme, use different imagery, colors, density and motion.

For music, make the arrangement match the requested ensemble and maintain real
voice leading. Four cello parts mean four composed voices, not simply renaming a
string pad. Check the selected GM programs, registers, simultaneous notes and
stereo placement. For sampled MIDI synthesis, use an explicit soundfont path;
do not silently copy a font from another project into the repository. Electronic
parts can instead use offline DSP with deliberately designed voices, envelopes,
effects and arrangement. Neither method requires a live AI API or a synthesizer
on the controller.

For lights, favor clear silhouettes and layered depth over additive smears. Keep
heads, tails and gaps legible at the installed pixel count. Preserve color and
accent headroom when several elements overlap; increasing overall light can wash
the palette toward white. Use `n`, not a fixed pixel count, and follow the SDK's
sandbox and state rules.

`MUSICAL_CONTEXT` and `LIGHT_SCORE` may be plain literal metadata in an animation.
They document the chosen context, cue times, phase offsets and intent; the render
program interprets them. They are not an automatically supplied runtime music SDK.
The bundle player uses the audio sample clock to present the rendered visual score.

## Preserve approved work

If the user approves the music and critiques the lights, use
`tools/music_rescore.py`: a new visual program, new rendered frames and a new
immutable bundle, with all original WAV bytes retained. Check the reported hashes
and a few stored frames against the animation. Do not resynthesize, normalize,
change tempo, or replace the soundfont during a visual-only revision.

When motion is approved and feedback is color-only, preserve its spatial masks,
tempo/mood relationship, attack clock, travel, tails, phrase gaps and transitions.
Separate chromatic treatment from the approved intensity/motion program when
useful. The Carol color revision verifies exact per-pixel maximum-channel
envelopes while changing chromaticity. That is one suitable invariant, not a
general definition of perceived brightness or a requirement for every revision.
Do not quietly redesign approved choreography to make a recolor easier.

Make substantive new music by authoring the requested notes and arrangement using
the renderer helpers, then creating a valid bundle. Existing builders are concrete
examples; changing only a filename or title does not create a new composition.

## Review behavior, not only brightness

Render a combined preview at the chosen listening volume. Inspect a timeline and
both attacks and the intervals between them: travel, tails, holds, clearing pauses,
passage transitions, dense runs, cadence and loop seam. Review a continuous excerpt
with contrasting passages when a short opening clip would hide the composition.

Choose checks that demonstrate the intended choreography. For example, measure a
chase head's displacement and phrase-wide coverage; inspect a tail's persistence
and taper; check that staircase shapes hold between notes and change after an
attack; verify dark windows and clearing during an actual phrase gap. Compare
spatial distributions after normalizing brightness so a scalar pulse cannot pass
as movement. Check intended offsets, frame quantization, endpoints and any chosen
points of coincidence separately. Finite frames and a positive accent contribution prove
rendering and responsiveness, not visual imagination.

Use continuous illumination as a requirement only when the artistic brief calls
for it. Do not turn the Sugar Plum example's cue counts, colors, scene boundaries,
chord spacing or coverage thresholds into universal defaults. If a draft is washed
out, uniform, too busy or visually generic, revise its spatial decisions even when
its timing tests pass.
Likewise, preserve Sugar Plum's tight responsiveness when revising that approved
performance, while allowing other pieces to choose different rhythmic relationships.
