# Scored music player

The first product piece, `quiet_hours`, follows the owner's preference for sedate
music: a steady 72 BPM, sparse piano/harp/celesta, soft sustained strings, and gentle
crossfades. No percussion, brass climaxes, reverse cymbals, or tempo jumps.

## Design

Opt-in live color variation is supported through a bundle's `color_variation`
object: `period_s` (6–60), `blend_s` (1–30, at most the period), `hue_range`
(0–0.12 turns), and `spatial_depth` (0–0.4). All four finite numeric fields are
required. The transport creates a fresh session seed, smoothly interpolates
bounded color targets on the sample clock, and preserves maximum channel
brightness, saturation and dark pixels. The clock continues across loops and
holds on pause. Older bundles remain byte-identical in their pixel output.
`music_rescore.py` copies a literal animation `COLOR_VARIATION` policy into the
manifest while preserving approved audio. `arabesque_chromatic_night` is the
first use; see `docs/ARABESQUE_MIDNIGHT_AURORA.md`.

Nighttime showpiece: `arabesque_midnight_aurora`, a complete expressive
solo-piano First Arabesque with folded aurora curtains, traveling silver lace,
orbital jewels and whole-string constellations. See
`docs/ARABESQUE_MIDNIGHT_AURORA.md` for its score analysis and reproduction.

Latest commissioned piece: `hall_of_the_mountain_king`. Its complete-score
chamber orchestration, accelerating shared timeline, whole-string movement and
review evidence are documented in `docs/MOUNTAIN_KING_COMPOSITION.md`. The owner
clarified that whole-string activations and movement patterns are useful when
appropriate, alongside sparse shapes and negative space.

Music and light follow independent scores with thematic harmony. Sharing an
output clock keeps their rhythmic relationship intentional; it does not require
matching notes to pixels. Scene development, anticipation, syncopation, cross-rhythm,
delayed answers, and visual silence are first-class choices. The original
cello-to-four-lamps projection was rejected by the owner as visually unimaginative
despite good music. Keep it as a diagnostic, not as the pattern for future pieces.

The owner subsequently clarified that independent scores still need regular,
perceptible actual beat synchronization. Short syncopated excursions are useful,
but long continuously loose sections are not. Keep thematic beat gestures and
clear downbeat/phrase returns, rather than relying only on a shared BPM/clock.

The dev-PC builder produces a versioned bundle containing stereo PCM audio,
60 fps RGB light frames, section/beat metadata, and a pre-rendered note bank.
The controller does no synthesis or neural beat tracking for this mode.

A sample-position transport owns playback, bounded overlay voices, pause, loop,
and volume. A stimulus gets a small immediate pixel acknowledgement, then a note
and colored gesture at the next eighth-note grid point that has not already been
submitted to the output device. The audio callback's DAC timestamp drives the
visible score position. An optional extra light delay accounts for downstream
speaker latency; physical alignment still requires calibration in the room.

The music source temporarily takes over frame output while preserving the selected
Python animation. Switching back to `mic`, `file`, `synthetic`, or `none` releases
the music stream and restores ordinary animation rendering. Music source selection
and playback options persist through the existing daemon state mechanism.

Microphone reactivity is opt-in. SpeexDSP acoustic echo cancellation receives the
actual mixed output reference, including overlays, aligned to capture timestamps.
An onset detector works on the residual with an absolute gate and cooldown.
If the microphone or echo canceller cannot start, the user gets an error; the
player does not silently fall back to reacting to its own output. Speaker/mic
placement and acoustic delay still need a room test before enabling unattended
microphone reactivity.

Bundles contain data only, are size bounded, and cannot reference paths outside
their directory. Upload validates the entire bundle before publishing it. A bundle
in use cannot be overwritten. Invalid or failed playback must leave the previous
audio source usable, and stop must release the device promptly.

The default master volume is deliberately low. PCM output is peak bounded, but
actual room loudness also depends on the speaker's volume control.

## Build and operate

Build on the dev PC; the soundfont must be supplied explicitly and is not copied
into the repository. numpy/scipy, FluidSynth, and ffmpeg are build dependencies.

```sh
.venv/bin/python tools/music_build.py --soundfont /path/to/GeneralUser-GS.sf2
./lights music push music/out/quiet_hours.zip
./lights music play quiet_hours --volume 0.25
./lights music status
./lights music trigger 0.4
./lights music pause
./lights music resume
./lights music volume 0.15
./lights music stop
```

`music stop` resumes the previously selected animation with audio analysis disabled.
`lights play NAME` also exits music mode. `lights stop` stops both music and frames.
Use `lights audio mic` to restore ordinary microphone-reactive animations.
Use `--once` to stop the score at its end rather than loop, or `--silent` to run
the score clock and pixels without an output device. `--mic` enables room reactions;
it requires PyAudio, simultaneous capture/output, and the `libspeexdsp1` package
installed by `deploy/deploy.sh`. It cannot be combined with `--silent`.

`--latency-ms` delays the pixels for additional speaker latency (0 by default).
`--echo-delay-ms` aligns the acoustic reference with the microphone (10 ms by
default). Set the microphone gate through `lightsd.json`'s existing `audio.gate`.
These are calibration values, not measurements supplied by the software.

The selected bundle, volume, loop/output/mic options, and delay settings persist.
The current CLI reads the saved source options and preserves unspecified settings
on `music play`; explicit `--volume`, `--once`/`--loop`, `--silent`/`--audible`,
`--mic`/`--no-mic`, `--latency-ms`, and `--echo-delay-ms` override them. With no saved
selection, the source defaults remain volume 0.25, loop/output on and microphone
off. Silent mode requires microphone reactivity off (`--silent --no-mic`).
The updated controller also retains playback options through source changes and
`none`; older installed controller code may still discard them, so verify returned
state until that update is deployed.
On restart, playback begins at the score's beginning; pause and overlay events
are session state. A device-open failure rolls back to the previous audio source;
a callback failure releases music playback and resumes the animation.

The generated `music/out/` directory is ignored by git. The builder also writes
`quiet_hours_levels.json` and a preview MP4 rendered through the actual Transport
class with five scripted manual stimuli. Neither soundfonts nor rendered audio
are required on the controller beyond the uploaded bundle. Build revisions with
a new output directory/name: installed bundles are immutable.

## API

### Automatic playlists and gallery editor

The gallery's `/playlist` page selects from the bundles actually installed on
the tree. Sequence mode wraps to the first entry. Shuffle chooses a random
entry other than the current one when multiple songs exist; with one song it
repeats that song. Entries are unique, ordered, and limited to 128.

The controller persists entries, mode, enabled state, current index and the last
acknowledged gallery revision. Playlist tracks play once; a background worker
advances only after the final submitted audio reaches its DAC timestamp and the
configured pixel delay has elapsed. Loading the next bundle happens outside the
frame lock and audio callback. Pausing prevents advancement. The list continues
without an open browser or working gallery connection.

Live edits preserve the playing track and its position. Removing it lets it
finish before advancing to its successor. Clearing the list disables automatic
advance. Disabling automatic advance returns the current song to single-track
looping. Starting begins at the first entry (a random entry in shuffle); Next
advances immediately. Directly selecting a song/animation/audio source exits
playlist mode. Volume, speaker, microphone selection and latency calibration
are preserved between songs. A failed next song disables automatic advance and
reports an error rather than retrying indefinitely.

Authenticated controller routes:

- `GET /api/playlist`: playlist configuration and runtime state.
- `PUT /api/playlist`: partial `{entries?, mode?, enabled?}` update.
- `POST /api/playlist/next`: advance immediately and enable the playlist.

Optional controller `lightsd.json` configuration:

```json
{"gallery":{"url":"https://lights.algoluna.com/api/tree/sync","token_file":"/home/shyam/.config/lightsd/gallery-token"}}
```

The token file contains the gallery's separate `TREE_BRIDGE_KEY`; it is not the
local controller API credential. See `site/README.md` for owner sign-in and
Worker setup. Gallery commands are applied once by revision; connection failures
leave local playback running. Playlist editing is owner-only by default.

All routes use the existing bearer authentication.

- `GET /api/music`: installed names and music status (null outside music mode).
- `PUT /api/music/bundles/NAME`: raw ZIP body, at most 160 MiB compressed or expanded.
- `POST /api/audio/source`: `{"source":"music","name":"quiet_hours","volume":0.25}`;
  optional `loop`, `play`, `mic`, `latency_ms`, and `echo_delay_ms`.
- `PATCH /api/music`: `{"paused":true}`, `{"volume":0.15}`, or `{"trigger":0.4}`.
- `POST /api/audio/source` with `{"source":"none"}`: exit music mode.

Status reports submitted and audible positions, voice count, accepted/rejected
stimuli, audio underruns, peak limiting, and microphone/reference errors. An
underrun reanchors presentation to the next device timestamp rather than advancing
lights from a separate wall clock. Pausing leaves the device open and fades to
silence. Looping includes a short, faded rest at the end of the piece.
The AC200 runs capture and playback through a single stereo duplex callback;
separate streams stalled or failed reference alignment on this controller. Other
microphones must support stereo capture at 48 kHz for this initial implementation.
A callback stalled for over one second is reported as a playback failure.

## Verification

```sh
.venv/bin/python -m pytest tests/ spikes/music/test_overlays.py -q
```

Tests cover bundle shape/rate/path validation and archive installation, sample
scheduling across sections and loops, bounded voices, pause/end behavior, output
headroom, future DAC timestamps, device cleanup and failed-open rollback, API
controls, and restored music selection. A native SpeexDSP test checks adaptation
against synthetic playback echo; it does not substitute for a speaker/mic test.

The quiet score's measured movement RMS spread is approximately 0.56 dB before
master volume; PCM peak is 0.22. At the default volume of 0.25 its backdrop peak is
approximately 0.055. Each overlay sample peaks at most 0.45 before its per-voice
gain (at most 0.1), the six-voice cap, and master volume. Final output is bounded
at 0.95 even for other valid bundles.

Still requiring an in-room check: preferred speaker volume, measured speaker/LED
alignment, acoustic echo delay and residual gate, room-sound recognition while
the music plays, and long-run underruns with other controller workloads.

### Controller check (2026-12-02)

The code and `quiet_hours` bundle were installed on the Orange Pi. Muted playback
through the AC200 jack advanced from the device clock, pause held the position,
and a manual trigger was accepted on the grid. A six-second muted duplex check
then ran with aligned capture/output reference, no microphone errors, and zero
reported output underruns. The prior `lamplight_one_by_one` animation and
`testbeat.mp3` source were restored after testing. These checks establish device
operation, not audible speaker quality or real-room echo rejection.

An isolated controller benchmark mixed the 110.67-second score in 11.30 seconds
with repeated triggers and sampled light frames; peak RSS was about 126 MiB.
It is not a measurement of live duplex/AEC CPU consumption.

## Christmas cello quartet

`christmas_cello_quartet` is a 172-second, four-part arrangement of the traditional
public-domain melody Silent Night: four candlelit entries, two verses with the
melody passing from cello I to cello II, an interlude, and a quiet closing cadence.
It stays at 60 quarter-note BPM in 6/8. Each part is monophonic and uses GM cello
(zero-based program 42) on its own MIDI channel and stereo position.

```sh
.venv/bin/python tools/christmas_cello.py --soundfont /path/to/GeneralUser-GS.sf2
./lights music push music/out/christmas_cello_quartet.zip
./lights music play christmas_cello_quartet --volume 0.25
```

The builder writes `animations/christmas_cello_quartet.py` from the same note
events used for MIDI, then renders that exact light program into the bundle.
Each cello occupies a quarter of the strip: ivory, cranberry, evergreen, and
candle gold. Pitch selects a pixel position within its voice's quarter; the bow
envelope shapes its brightness. The closing chord gathers a small center star.
The standalone animation is suitable for gallery simulation; synchronized
music playback uses the bundle rather than activating the Python animation alone.

The full preview has no injected overlay stimuli: it contains exactly the four
scored cello parts. Optional manual overlays use cello samples too. The initial
render contains 212 notes, has a PCM peak of approximately 0.144 and RMS of 0.028,
and its two verses differ by approximately 0.17 dB in RMS level. The player keeps
the existing USB speaker selection and the same 0.25 master volume as Quiet Hours.

## Re-score the lights without changing the music

`christmas_reverie` replaces the quartet's original note projection with an
independent visual narrative. The owner approved the quartet audio; the backdrop
and overlay sample files are copied byte-for-byte from the existing bundle.

```sh
.venv/bin/python tools/music_rescore.py \
  --bundle music/out/christmas_cello_quartet \
  --animation animations/christmas_reverie.py \
  --out music/out/christmas_reverie --preview-volume 0.75
./lights music push music/out/christmas_reverie.zip
./lights music play christmas_reverie --volume 0.75
```

The rescorer validates the source bundle and sandboxed animation, renders new light
frames, records `MUSICAL_CONTEXT` and `LIGHT_SCORE` metadata, checks audio asset
hashes, and publishes a new immutable bundle. It preserves musical sections and
notes as context, but does not use them to generate visual events. There is no
FluidSynth call or new audio normalization. Preview volume affects the preview
only; retain the current player volume when switching scores.

Seven overlapping scenes tell the visual story: candlelit windows, drifting snow,
traveling Christmas garlands, a star crossing the interlude, a lantern procession,
a snowy evergreen star garden, and homecoming. Transitions have their own phrase
offsets. Lantern accents use a 3:2 cross-rhythm against the dotted pulse; two golden
paths resolve into a star at 161.5 seconds, after the closing chord begins at 160.
Motifs recur and transform across the strip instead of reserving four fixed
instrument/color regions.

## Snow Bells and Icicle Suns

An original daytime Christmas piece at 112 BPM in D major, about 158.29 seconds.
Celesta and glockenspiel exchange a recurring bell refrain over marimba,
pizzicato strings and acoustic bass; a flute carries the contrasting answer.
The upbeat brief overrides the earlier sedate default. Its initial render has
1,383 notes, PCM peak 0.22, average RMS approximately 0.031, and section RMS
spread approximately 1.4 dB. It preserves the selected USB speaker and master volume.

```sh
.venv/bin/python tools/snow_bells.py --soundfont /path/to/GeneralUser-GS.sf2
./lights music push music/out/snow_bells_icicle_suns.zip
./lights music play snow_bells_icicle_suns --volume 0.75
```

`animations/snow_bells_icicle_suns.py` is independently authored. Its visual cues
use quarter-note beats: swinging snow-bell figures, growing crystalline teeth,
refracted suns, counter-moving snow/ribbons, and a Christmas sun parade resolve
into a prismatic sunbow. Three-beat figures and half-beat offsets play against
the four-beat music; the closing visual resolution is deliberately later than
the final chord. It does not read MIDI notes or reserve regions for instruments.

The bundle's compact manifest points to a separate `score.json` for the full
musical note list, alongside its MIDI and light-score source. The preview has no
injected room events. Microphone reactivity is left at the existing selection.

### Regular beat synchronization revision

`snow_bells_beat_sync` preserves all four original Snow Bells WAV files byte for
byte and is the preferred current performance of this track. The original
bundle remains available as an audio source and historical version. The revision
updates the visual score: bell rims/clappers, icicle tips, traveling
golden knots, prism glints, and parade ornaments articulate every quarter beat;
bar starts are emphasized. The background scenes retain their spatial motion and
brief counterpoint, and the bell figures settle on each bar. The sunbow now
resolves with the final chord at beat 284 instead of arriving at beat 286.5.

This revision implements the owner's request for a perceptible pulse throughout
Snow Bells, with brief syncopated excursions. That timing choice belongs to this
performance; other pieces may use sustained looseness, syncopation or independent
motion according to their music and creative vision. Tests check actual rendered accent contribution at every
quarter beat (after the opening fade), release between beats, the musical bass
downbeat grid, and the synchronized final cadence. Frame-quantized alignment is
verified offline; perceived speaker/LED alignment still needs the owner's room
feedback if there is a consistent physical output delay.

```sh
.venv/bin/python tools/music_rescore.py \
  --bundle music/out/snow_bells_icicle_suns \
  --animation animations/snow_bells_beat_sync.py \
  --out music/out/snow_bells_beat_sync --preview-volume 0.75
```

### March of the Penguins

An original 104 BPM, 2/4 woodwind march in B-flat major: bassoon and clarinet
trade a recurring theme over pizzicato strings, tuba, woodblock and light
glockenspiel. The 152-second independent visual story follows footprints,
waddling processions, drifting ice floes, a huddle, belly slides and a final
gathering. Feet and ice splashes accent every quarter beat, with stronger bar
starts; the final gathering resolves with the chord at beat 252. Microphone
reactivity follows the existing runtime selection rather than being enabled by
the composition. Tests verify actual musical beat events and rendered visual
accent contribution throughout the march.

```sh
.venv/bin/python tools/penguin_march.py --soundfont /path/to/GeneralUser-GS.sf2
./lights push animations/march_of_the_penguins.py
./lights music push music/out/march_of_the_penguins.zip
```

### Strasburg Railway

An original 134-second pastoral railway journey in G major, 96 BPM and 4/4.
Acoustic guitar and upright bass carry a rolling rhythm beneath fiddle,
harmonica and piano; soft flute calls suggest a distant whistle. The independent
light score follows a copper locomotive and emerald, amber-windowed coaches
from the depot through farmland, over a blue trestle, past orchards and home.
Driving-wheel glints land on every quarter beat, steam renews on bar starts,
and the train settles at beat 204 with the final G-major chord. Audio RMS stays
between .025 and .030 across movements; microphone reactivity is not enabled by
the composition. `tests/test_strasburg.py` checks the musical beat grid, all
rendered beat anchors at both 20 and 100 LEDs, accent release and loop rest.

```sh
.venv/bin/python tools/strasburg_railway.py --soundfont /path/to/GeneralUser-GS.sf2
./lights push animations/strasburg_railway.py
./lights music push music/out/strasburg_railway.zip
```

### The Fire March

An original 164-second neoclassical electronica miniature in eight movements,
108 BPM and 4/4, moving from D minor to a final D-major chord at beat 284.
Piano, cello, strings and horn meet synth bass, arpeggios, a soft synthesized
kick, offbeat noise hats and a dotted-eighth additive-synth echo. Electronic
layers are rendered offline by `tools/fire_march.py` before level normalization;
they require no runtime synthesizer. Section RMS remains approximately .023-.027
and peak stays below .20 before the user's master volume.

`animations/the_fire_march.py` independently develops kindling, ember processions,
flame arches, cool glass, crossing streams, a crown and a final hearth. Traveling
gold knots accent every quarter beat with stronger bar starts. The climax grows
through arrangement and spatial density while levels stay controlled. The sample
bank contains celesta notes; microphone reactivity follows the existing runtime
selection. `tests/test_fire_march.py` checks the real bass/percussion beat grid,
all visible beat anchors at 20 and 100 LEDs, release, determinism and loop rest.

```sh
.venv/bin/python tools/fire_march.py --soundfont /path/to/GeneralUser-GS.sf2
./lights push animations/the_fire_march.py
./lights music push music/out/the_fire_march.zip
```

### Clair de Lune for Fireflies

The complete Debussy piano score from Mutopia-2010/12/21-1778, rendered as a new
quiet solo-piano performance. The public-domain LilyPond source, generated MIDI
and attribution are retained in `music/scores/`. This is an interpretation of
Debussy, not an original composition or a commercial recording. The score's
1,468 note events become 1,464 sounding notes after merging overlapping unisons
between staves; tests verify coverage of every original note interval.

The meter is 9/8, with dotted-quarter pulse 48 (quarter-note 72). Duration is
273.75 seconds including a five-second tail. The final D-flat-major chord begins
at dotted pulse 213. The independent firefly score develops moonrise, answering
pairs, a silver stream, a canopy and a closing moonpath. Soft reflection gestures
mark the regular dotted pulse, while brighter glints follow the first actual
piano attack in each occupied pulse, never more than two pulses apart. Pitch is
not mapped to LEDs. Microphone reactivity follows the existing selection.

```sh
.venv/bin/pip install mido
.venv/bin/python tools/clair_fireflies.py --soundfont /path/to/GeneralUser-GS.sf2
./lights push animations/clair_de_lune_for_fireflies.py
./lights music push music/out/clair_de_lune_for_fireflies.zip
python3 tools/lights_site.py publish clair_de_lune_for_fireflies --prompt 'Clair de Lune for Fireflies'
```

The publishing tool automatically uses the scored preview for the main-page
clip. Keep `music/out/clair_de_lune_for_fireflies_preview.mp4` available when
republishing. Use the source API to preserve volume, loop, mic and latency options
when changing live playback.

### Icy Techno Blitz

An original 132 BPM F-sharp-minor psychedelic techno-house track, 384 beats plus
a four-second tail (178.545 seconds). The brief explicitly asks for an energetic
exception to the usual restrained style. Offline DSP generates four-on-the-floor
kicks, claps, shuffled hats, offbeat sub bass, detuned house stabs, an acid line,
a recurring lead hook and FM ice bells. The synth bus ducks under each kick.
The 32-beat frozen breakdown retains a quieter actual kick; a 48-beat build
releases a 96-beat drop at beat 256. The final chord lands at beat 380.

The independent light score develops crystalline portals, mirrored tunnels,
prisms, acid fractures, suspension, convergence and a neon blizzard. Spatial
crystal impacts accent every kick; there is no note-to-pixel projection. The
master peaks at .62 before the saved runtime volume, with RMS about .112 and a
deliberate breakdown/drop contrast. Existing firmware limits remain in effect.
Microphone selection is preserved. No soundfont or runtime synthesis is needed.

```sh
.venv/bin/python tools/icy_techno_blitz.py
./lights push animations/icy_techno_blitz.py
./lights music push music/out/icy_techno_blitz.zip
python3 tools/lights_site.py publish icy_techno_blitz --prompt 'Icy Techno Blitz - a psychedelic techno house extravaganza'
```

The main-page clip uses an audiovisual excerpt from the drop at 116.364 seconds.
The full scored preview is `music/out/icy_techno_blitz_preview.mp4`.

### Mortal Combat Deep House

An original 126 BPM C-minor deep techno-house arena composition: 352 beats and
a four-second tail (171.619 seconds). A syncopated six-note bass pattern meets
minor-seventh dub stabs, metallic FM calls, a low synth lead, resonant tom fills
and a steady four-on-the-floor kick. Stereo echoes answer the dub chords and
metallic voices, while sidechain gain leaves room for the kick. The breakdown
runs from beat 144 to 176, the main drop begins at 224, and the final C-minor
chord lands at 348. The offline master peaks at .54, RMS approximately .109.

The independent light score opens bronze gates around red and jade forces,
develops circling footwork and crossing strikes, pauses in a dark chamber, then
releases traveling shock rings before a bronze convergence. Beat-lit floor
tiles remain visible through each scene. `tests/test_mortal_combat.py` verifies
musical structure, every actual kick, breakdown/drop contrast, rendered beat
impacts at 20 and 100 LEDs, deterministic synthesis and the loop seam.

```sh
.venv/bin/python tools/mortal_combat.py --preview-volume 0.20
./lights push animations/mortal_combat_deep_house.py
./lights music push music/out/mortal_combat_deep_house.zip
python3 tools/lights_site.py publish mortal_combat_deep_house --prompt 'Mortal Combat deep techno house'
```

The main-page clip is an audiovisual drop excerpt beginning at 106.667 seconds.
The preview defaults to 20% to match the owner's latest volume selection; live
playback still preserves the actual saved source settings. Microphone reactivity
is not enabled by this composition; its prepared response bank contains metallic
C, E-flat and G notes and uses the existing generic reactive overlay.

### Dance of the Sugar Plum Fairy

A new piano-and-glockenspiel arrangement of the 53-measure public-domain
Tchaikovsky score retained as `music/scores/tchaikovsky_sugar_plum_fairy.mxl`.
Attribution is in `music/scores/SUGAR_PLUM_ATTRIBUTION.md`. The MusicXML reader
handles staves, chords, backup/forward timing, ties and staccato, and rejects
unexpanded repeats or unexpected measure lengths. Every source note is covered
by the piano arrangement; the upper staff is lowered an octave, selected low
notes receive octave reinforcement, and the top melodic line also sounds on
glockenspiel. GM programs are exactly piano 0 and glockenspiel 9.

The performance is in E minor, 2/4 at quarter-note 72: 106 beats plus six seconds
of resonance, totaling 94.333 seconds. A low-frequency shelf and stereo hall
tail give the piano depth while the bells retain their attack. The master peaks
at .50 before the requested 100% runtime volume. The independent fairy score
opens a pearl curtain, develops gold/rose rings and jade ribbons, reveals a
crystal palace and gathers a grand fairy company into a star at the final chord
on beat 105.5. Outer star points keep late beat glints visible beside the dense
central cluster. The test suite checks source-note coverage, two-instrument
orchestration, low register, cadence, and visible beat anchors at 20 and 100 LEDs.

```sh
.venv/bin/python tools/sugar_plum_fairy.py --soundfont /path/to/GeneralUser-GS.sf2 --preview-volume 1.0
./lights push animations/sugar_plum_fairy.py
./lights music push music/out/sugar_plum_fairy.zip
python3 tools/lights_site.py publish sugar_plum_fairy --prompt 'Dance of the Sugar Plum Fairy, piano and glockenspiel. Deep and resonant. Fairy light dance extravaganza.'
```

The bundle includes source attribution and a glockenspiel E/G/B response bank.
Microphone reactivity stays at the existing selection. This commission explicitly
requests 100% volume; preserve the other source options when selecting it.

### Sugar Plum Grand Ballet: Full-String Revision

The owner approved the audio but found the sparse light display too loosely
connected to the music. `sugar_plum_grand_ballet` preserves the backdrop and all
three glockenspiel WAVs byte-for-byte, replacing only the visual score. The
approved Sugar Plum performance remains the musical source.

The new animation embeds 486 grouped piano attack cues and 197 glockenspiel
attack cues from the original bundle's `score.json`. Each tuple contains the
quarter-beat onset, bounded emphasis and contour direction. These cues drive
broad spatial fans and traveling ribbons; pitches do not reserve individual
pixels or instrument regions. All 100 LEDs participate in the illuminated stage.
At representative passages, all 100 exceed channel level 35, compared with
12-38 in the original. Color-preserving gain accents and a soft shoulder leave
room for local motion and rhythmic articulation.

Passage changes follow the actual score: opening piano footsteps, bell entrance
at beat 8.5, repeated answer at 24.5, piano-led middle at 32, bell runs at 62,
high-register return at 74.5, full-company reprise at 90.5, closing phrases at
98.5, final run at 104.5 and full-string bloom with the last chord at 105.5.
Quarter-note landing ranks remain clear between written attacks. This is authored
music-responsive choreography; the live microphone remains a separate selection.

```sh
.venv/bin/python tools/music_rescore.py \
  --bundle music/out/sugar_plum_fairy \
  --animation animations/sugar_plum_grand_ballet.py \
  --out music/out/sugar_plum_grand_ballet --preview-volume 1.0
./lights push animations/sugar_plum_grand_ballet.py
./lights music push music/out/sugar_plum_grand_ballet.zip
```

Tests verify that every cue matches a real approved-score attack with no early
lookup, broad gesture contribution at the actual frame-quantized onsets, whole
string coverage including both ends, deterministic random access and loop rest.
The rescore manifest records the unchanged audio hashes. Physical speaker/LED
offset still depends on the installation's latency calibration.

### Sugar Plum Fairy Theatre: Movement And Negative Space

The owner liked Grand Ballet's responsiveness but rejected its predominantly
pulsing, continuously illuminated texture. `sugar_plum_fairy_theatre` retains
the approved audio and the verified 486 piano/197 bell timing cues while making
the musical passages drive spatial behavior. The analysis and design rationale
are in `docs/SUGAR_PLUM_CHOREOGRAPHY.md`.

The opening has separated staccato footsteps. The bell theme advances a bright
fairy head and tapered streamer through the entire string, then freezes briefly
and clears during the actual bell gaps. Its repeat becomes mirrored chases.
Descending piano chords become held staircase blocks. Rising chord groups and
triplet runs alternate staircase and braided-streamer patterns at beats 40/44,
48/52. Chord bursts open gates with visible breaks at 56-62. Rapid piano/bell
figures drive ricocheting comet positions at 62-74.5. The high-register theme
returns as crowned streamers, then a multi-head procession. Short coda phrases
bow, stop and clear; the last ascending run opens a seven-star constellation on
the final chord at 105.5.

True chord cues require at least three simultaneous piano pitch classes and
are spaced at least a beat apart. They provide the broad blooms the owner likes,
without turning every rapid note into a global flash. Actual low-octave attacks
also retain small traveling landings during breaks. The entire string is used
over each phrase; continuous illumination is deliberately not a requirement.

Tests check actual score/chord timing, chase displacement, persistent tails,
phrase-gap clearing, held staircase geometry, shape changes after normalizing
brightness, phrase-wide coverage, dark windows, beat/chord responsiveness,
determinism and the final arrival. All four WAVs are copied byte-for-byte.

```sh
.venv/bin/python tools/music_rescore.py \
  --bundle music/out/sugar_plum_fairy \
  --animation animations/sugar_plum_fairy_theatre.py \
  --out music/out/sugar_plum_fairy_theatre --preview-volume 0.30
./lights push animations/sugar_plum_fairy_theatre.py
./lights music push music/out/sugar_plum_fairy_theatre.zip
```

Use the saved source options to switch playback, preserving the latest 30%
volume and microphone selection. This is score-responsive choreography;
the generic live reactive overlay remains a separate runtime facility.

### Pachelbel Canon In D

The complete licensed Mutopia score for three violins and cello, with the violin
parts entering at beats 8, 16 and 24 over the repeating eight-note cello ground.
All 1,956 written notes are retained. Quarter-note tempo is 55; the final D-major
chord begins at beat 224 and the music ends at 225, followed by a six-second tail.
Duration is 251.455 seconds. Three separate violin channels use GM 40, with cello
on GM 42. The master peaks at .30 with RMS approximately .0365 before runtime
volume. New dynamics, stereo placement and a short room tail shape the performance.

`docs/PACHELBEL_CANON_COMPOSITION.md` maps the score's entrances, running figures,
spacious lead phrases, cascades, ornaments and closing variations to the visual
form. The visual subject follows the first violin's 593 events and is answered
eight beats later by each additional strand. A non-binary traversal keeps regular
running figures from collapsing all three visual strands onto one position.
All strands use the full stage and rotate through the palette. Hollow arches
deliberately linger across notes; a late twelve-beat visual procession flows
independently of local attacks. The ground and final cadence provide structural
coincidence without a global metronome flash.

Source engraving by Michael Fischer v. Mollard, Mutopia-2015/09/02-2047, CC BY 4.0;
the retained sources and attribution are in `music/scores/pachelbel_canon/`.
The preview includes visible credits and license information, which remain in
gallery excerpts. No third-party recording is used. MIDI parsing requires mido.

```sh
.venv/bin/python tools/pachelbel_canon.py --soundfont /path/to/GeneralUser-GS.sf2 --preview-volume 0.30
./lights push animations/pachelbel_canon_d.py
./lights music push music/out/pachelbel_canon_d.zip
python3 tools/lights_site.py publish pachelbel_canon_d --prompt 'Pachelbel Canon in D'
```

The main-page 24-second excerpt begins at eight seconds and includes all three
violin entrances. Preserve saved volume, output, looping and microphone options
when selecting the bundle. A violin response bank is prepared; live microphone
reactivity is not enabled by this composition.

### Raga Studies and Stillwater Lullaby

Seamless loops with slow, dark-grounded light scores. `tools/loop_bundle.py` packages
them; rebuilding from the same inputs reproduces the same audio and lights.

| Design | Length | Sound |
|---|---|---|
| `bhairavi_lamplight`, `mohanam_morning_light` | 72 s, 60 s | original melodies over a drone |
| `brass_and_indigo` | 96 s | original Naattai and Malkauns movements, modeled plucked strings |
| `stillwater_lullaby` | 64 s | original lullaby in D |
| `naattai_opening`, `malkauns_night_water` | 42 s, 64 s | excerpts of Saraga recordings |

The original pieces are computed in numpy and need no soundfont. The Saraga excerpts
are CC BY-NC 4.0: noncommercial use only, with the performers credited. The recordings
are not kept in this repository; pass a local copy, and the builder writes the credits
into the bundle and its preview.

```sh
.venv/bin/python tools/bhairavi_lamplight.py     # or mohanam_morning_light, brass_and_indigo, stillwater_lullaby
.venv/bin/python tools/raga_recording_loops.py naattai /path/to/ninne-bhajana.mp3
.venv/bin/python tools/raga_recording_loops.py malkauns /path/to/raag-malkauns.mp3
```

### Trepak

See [Trepak — Fireworks](TREPAK_COMPOSITION.md) for the arrangement, light score and build command.
