# First Arabesque — Midnight Aurora

## Chromatic Night color revision

`arabesque_chromatic_night` preserves all four approved WAVs byte-for-byte and
retains the original cues, geometry, movement and 2.2/1.3-second transitions.
The owner found the initial fixed blue/violet palette uninspiring and requested
more variety and controlled randomness for surprise and discovery.

Eight authored families supply distinct warm/cool relationships: peacock/copper,
ultraviolet/citron, rose/emerald, lapis/saffron, coral/sea glass, garnet/brass,
opal/citrine and orchid/lime. Each musical movement starts with a deliberate
family; seeded phrase choices reveal related families over four-beat fades.
Subtle undertones give the moving shapes depth without filling dark gaps.

The bundle also opts into a small live color layer in the transport. A fresh
session seed generates smooth new hue targets every 11 seconds, blending over
five seconds. Maximum hue displacement is 0.065 turns (23.4 degrees), with 28%
of the variation in a slow, coherent spatial wave. Saturation and maximum channel
brightness are retained; neutral pearl accents remain neutral. The sample clock
freezes the colors on pause, continues them across musical loops, and makes
repeated reads of the same moment stable. Each new playback chooses a fresh
seed. This is live variation, not merely a randomized video repeating unchanged.

Only bundles declaring the validated `color_variation` policy use this layer.
Other music bundles retain their original output. The schema is bounded data;
no animation code executes in the playback callback. The full preview includes
one live realization; the review timeline also compares the same musical
moments on consecutive loops.

```sh
.venv/bin/python tools/music_rescore.py \
  --bundle music/out/arabesque_midnight_aurora \
  --animation animations/arabesque_chromatic_night.py \
  --out music/out/arabesque_chromatic_night --preview-volume .90
```

Preview: `music/out/arabesque_chromatic_night_preview.mp4`. Review:
`music/out/arabesque_chromatic_night_timeline.png`. Keep the selected output,
volume, microphone and delay settings when selecting the revision.

Verification: all 129 project/music tests passed. All four WAV hashes match the
approved original. An on-controller check processed 100 pixels in approximately
1.07 ms per color frame, retained maximum-channel brightness, and confirmed
different colors at the same musical instant on consecutive loops. Live status
confirmed the revision playing at 90% with `color_variation: true`.

Owner commission, 2026-12-02: choose an impressive new work, both music and
effects, for nighttime dazzle. Latest preferences include whole-string movement
where it belongs and smooth transitions between visual movements. Preserve the
current output, volume, microphone and calibration selections when playing.

## Music

Claude Debussy's complete Première Arabesque, L66 No.1, from the public-domain
Mutopia-2011/10/25-1777 edition by Keith OHara (Durand et Fils, 1904). The
unmodified MIDI and LilyPond sources and attribution are retained in
`music/scores/arabesque/`. This is a newly synthesized solo-piano performance,
using General MIDI acoustic grand (program 0), not a third-party recording.

The source contains 1,448 note entries across the two staves, ending at beat 423.
Four shared-staff unisons at identical onsets are deduplicated, leaving 1,444
performed notes. Every distinct written pitch/onset survives. A rearticulation
ends any preceding same-pitch note rather than leaving overlapping MIDI unisons.
Melodic emphasis, lighter bass, phrase swells and quiet coda shape the dynamics.

The original MIDI's constant 144 BPM is replaced by an expressive 80–122 BPM
performance map. The A-major middle breathes more slowly; mosso figures gather
pace, the Risoluto broadens, the E-major reprise flows again, and the coda yields.
Linear seconds-per-beat ramps are integrated analytically for note timestamps.
The visual quarter-beat table approximates this with less than 0.3 ms error,
well below one 60 fps frame. Duration: 247.73975 seconds, including seven seconds
of final resonance. PCM peak: 0.33997; overall RMS: 0.03937. Main passages range
approximately 0.027–0.049 RMS, with a much quieter closing decay. Uniform gain
preserves the phrase dynamics.

## Visual passage map

| Beat / seconds | Musical evidence | Spatial action |
| --- | --- | --- |
| 0 / 0.00 | Interlocking opening triplets | Two fine comet paths emerge from black |
| 8 / 4.29 | Sustained opening melody over flowing figures | Folded blue/amethyst aurora curtains and a silver traveler |
| 64 / 33.87 | Long upper phrases, returning arpeggios | Opposing silver/cyan bridges with lower-hand filigree |
| 100 / 53.75 | Lower register, sustained phrases, rising run | Hollow crystal terraces expand through the string |
| 152 / 82.09 | A-major Tempo Rubato | Five suspended jewels orbit slowly against darkness |
| 184 / 101.96 | Mosso triplet runs and crescendos | Three running-note-led meteor streamers with persistent tails |
| 216 / 120.01 | A-major lyrical theme returns | Open paired petals revolve around three drifting centers |
| 248 / 139.91 | C-major Risoluto, then dim. molto | Broad jewel-colored doors open on actual chord arrivals, then drain |
| 280 / 159.07 | E-major theme returns and builds | Familiar curtains return with a growing whole-string field and moving gold constellation |
| 344 / 192.89 | New long melodic phrases | Broad blue/cyan canopy, traveling dark windows, silver points |
| 374 / 210.29 | Long held coda notes | Sparse, slow five-jewel orbit; space replaces rapid sparkle |
| 390 / 220.77 | Closing arpeggiated figures | Ascending silver/amethyst double helix and fine cyan lace |
| 418 / 237.06 | Final E-major chords at 418, 419, 421; low E at 422 | Five stars gather, leaving a slow, quiet nightfall |

The program uses 1,009 real attack onsets, 217 sustained upper-voice cues and 35
actual three-pitch-class chords spaced at least four quarter beats apart.
Attack counts advance trajectories without assigning pitches to fixed pixels.
Held phrases sustain continuous independent motion. Broad fields and chord
arrivals contrast with dark corridors and small silhouettes; rapid notes do not
trigger repeated global flashes.

All movements overlap through cubic-eased 2.2-second dissolves; the closing
movements use 1.3 seconds. Both outgoing and incoming patterns keep moving during
the overlap. The final rest fades fully to black at the loop seam. The five-star
closing constellation is a quiet musical resolution, not an unrelated loud climax.

## Review and reproduction

The full rendered timeline and representative frames across all musical
passages were inspected. The full audiovisual preview is rendered through the
same transport used by the controller. Render checks do not claim that the room
speaker was heard or the physical tree observed.

Tests cover complete source coverage, final harmony, expressive timing, actual
cue origins, chord spacing, full-stage traversal, tapered tails, shape changes,
sparse/broad contrast, smooth overlapping movements, random-access determinism,
20/100-pixel scaling and the loop seam.

```sh
.venv/bin/python tools/arabesque_aurora.py --write-cues
.venv/bin/python tools/arabesque_aurora.py \
  --soundfont /home/shyam/projects/thanks-a-lot/sf/GeneralUser-GS.sf2 \
  --preview-volume .90
./lights push animations/arabesque_midnight_aurora.py
./lights music push music/out/arabesque_midnight_aurora.zip
```

The preview and review timeline are
`music/out/arabesque_midnight_aurora_preview.mp4` and
`music/out/arabesque_midnight_aurora_timeline.png`. The prepared response bank
contains piano E/G-sharp/B samples; microphone reactivity remains a separate,
preserved runtime choice.
