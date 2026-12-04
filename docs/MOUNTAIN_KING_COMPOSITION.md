# In the Hall of the Mountain King

## Fire revision, 2026-12-02

The owner's requested palette and movement-transition revision is
`mountain_king_fire`, authored in `animations/mountain_king_fire.py`. It preserves
the original performance and all three bassoon response WAVs byte-for-byte using
`tools/music_rescore.py`; the original bundle remains available unchanged.

Ember red, flame orange, lava amber and hot gold replace jade and violet. Major
movements dissolve through 1.2–1.8-second cubic-eased overlaps, with both patterns
continuing to move on the original musical clock. The opening uses a shorter
0.65-second overlap. The quiet coda and final grace-run entry use shorter,
forward-only transitions so the closing dark pause remains intact.

Chase positions and marching ranks ease between real attacks over up to 140 ms;
continuous phase motion replaces the small jump caused by resetting per-note
motion offsets. Actual note accents, chord blows and whole-string activations
retain their original timing. The warning passage dims gradually rather than
stepping immediately to 60%.

The full fiery timeline and five continuous transition windows were inspected.
Eleven focused tests passed for retained score cues, warm palette, evolving
overlaps, movement continuity, whole-string accents, rests, scaling and rescore
audio preservation. Full preview:
`music/out/mountain_king_fire_preview.mp4`; review image:
`music/out/mountain_king_fire_timeline.png`.

```sh
.venv/bin/python tools/music_rescore.py \
  --bundle music/out/hall_of_the_mountain_king \
  --animation animations/mountain_king_fire.py \
  --out music/out/mountain_king_fire --preview-volume .90
```

Owner commission, 2026-12-02. Keep the selected output, 90% volume, looping,
microphone-off selection and current calibration. The owner explicitly clarified
that whole-string activations and movement patterns are useful when appropriate;
negative space is a compositional option, not a prohibition on broad illumination.

## Musical form

The retained Mutopia 1888 MIDI and LilyPond source contain Grieg's complete piano
arrangement: 1,453 source notes, including the opening octave, grace figures,
left-hand tremolo and final chord. Every source note retains its pitch and onset
under the shared performance tempo map. Durations follow that map with a minimum
25 ms gate for the shortest grace notes. This is a new chamber
orchestration, not a recording of the original orchestral score.

The bassoon carries the low opening theme; clarinet takes the register change at
beat 100. Plucked strings and contrabass provide the low march. Bowed cello joins
at 132, violin doubles the gathering phrase at 164 and takes over at 196.
Selected real bass attacks receive octave horn reinforcement in the pursuit.
There are 1,656 arranged notes. Programs and stereo placement are explicit in the
builder. No percussion or additional harmonic progression is invented.

Quarter-note tempo is 138 through beat 132, accelerates to 154 at 196, then to
180 at 332. Linear seconds-per-beat ramps are integrated for musical timestamps;
the animation interpolates their integer-beat timestamps with less than 0.1 ms
error. The total duration is 144.94248 seconds including six seconds of resonance.
One fixed normalization preserves the modest crescendo and sudden quiet coda:
PCM peak 0.41998, overall RMS 0.04224, with main passage RMS approximately
0.028–0.053. Runtime volume is separate from those measurements.

## Spatial score

| Beat / time | Musical evidence | Visual behavior |
| --- | --- | --- |
| 0 / 0 s | Held opening octave | A narrow violet seam in the mountain |
| 4 / 1.739 s | Low, staccato march theme | Jade and bronze footsteps traverse the entire string, leaving short separated prints |
| 68 / 29.565 s | Low theme returns | A second torch answers in reverse; tails remain legible |
| 100 / 43.478 s | Upper-register melody | Opposing bronze and violet streamers unfurl |
| 132 / 57.391 s | Growing dynamics, accelerando | Five moving ranks with dark corridors; phrase arrivals activate the whole string |
| 164 / 70.943 s | Fuller texture, violin doubling | Paired gates open and close across each phrase, with a traveling jade head |
| 196 / 83.772 s | Più vivo, high violin theme | Counter-running ranks; broad bronze arrivals |
| 260 / 107.859 s | High-register full court | Whole-string mineral-color flow crossed by dark slashes; cuts close on four-beat landings |
| 292 / 119.268 s | Grace runs and isolated chord blows | Local violet fuses launch fractured whole-string bronze activations; releases clear |
| 332 / 132.932 s | Quiet, increasingly close grace figures | Smaller warning blows and gates |
| 340 / 135.599 s | Melody rest over low tremolo | Sparse subterranean motion, then a true dark window |
| 348.75 / 138.515 s | Final grace run and chord | Convergence into a broad final arrival, draining to black |

544 actual upper-staff attack cues drive the motion. Event count and phrasing
steer position; pitch does not assign a fixed pixel or region. Large chord blows
are identified from actual simultaneous high notes after grace figures. Most
rapid notes move shapes rather than flashing the whole field. The final bloom
opens over 110 ms as a deliberate expansion, while the chord source time remains
the actual written event.

## Review and operation

The full rendered timeline and representative frames were inspected, including
the transition from separated travel to whole-string moving fields, the grace
figures, quiet coda and final decay. The combined preview contains audio and
video for the full performance; no listening claim is implied by render checks.
Tests verify all source-note coverage, orchestration, tempo map, actual cue
timing, whole-stage traversal, tapered tails, changing spatial shapes,
whole-string activations, the closing rest, determinism and 20/100-pixel scaling.
The focused suite plus player/bundle/visual-score checks passed (26 tests).

```sh
.venv/bin/python tools/mountain_king.py --write-cues
.venv/bin/python tools/mountain_king.py \
  --soundfont /home/shyam/projects/thanks-a-lot/sf/GeneralUser-GS.sf2 \
  --preview-volume .90
./lights push animations/hall_of_the_mountain_king.py
./lights music push music/out/hall_of_the_mountain_king.zip
./lights music play hall_of_the_mountain_king --volume .90
```

Assets: `music/out/hall_of_the_mountain_king.zip`, full
`music/out/hall_of_the_mountain_king_preview.mp4`, and
`music/out/hall_of_the_mountain_king_timeline.png`. Source attribution is retained
in `music/scores/mountain_king/ATTRIBUTION.md` and the bundle.
