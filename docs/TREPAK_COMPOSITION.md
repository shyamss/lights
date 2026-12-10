# Trepak — Fireworks

A 72.495-second arrangement and independent light score for the 100-pixel tree.
The complete 76-bar piano reduction supplies the tune, harmony and articulation;
this is a new chamber-orchestral arrangement, rather than a reconstruction of
Tchaikovsky’s orchestration. The source and engraving credit are in
[music/scores/trepak/ATTRIBUTION.md](../music/scores/trepak/ATTRIBUTION.md).

## Musical development

An eight-quarter-note percussion introduction leads into the full dance. Nine
sampled voices provide violin, viola, cello, bass, pizzicato strings, flute,
horn, trumpet and timpani. Newly synthesized bass drum, snare, tambourine and
cymbal supply percussion independently of the General MIDI melodic channels.
All 1,029 sounding source notes survive in the arrangement. The weighted middle
reduces percussion and changes the string texture; brass and percussion gather
again toward the close. The source stringendo and Prestissimo motivate the ramp
from 138 to 180 quarter notes per minute. One final chord arrives at 67.660s,
with a bass-drum/snare/cymbal impact, then resonance and a dark pause.

| Time | Passage |
| --- | --- |
| 0.00s | Ignition |
| 3.48s | The dance strikes |
| 10.43s | The first answer |
| 17.39s | The dancers leap |
| 24.35s | The high flame |
| 31.30s | The moonlit turn |
| 38.26s | The heavy tread |
| 45.22s | Pressure in the glass |
| 52.17s | The full company |
| 56.52s | Stringendo |
| 65.23s | Prestissimo |
| 67.66s | The final explosion |

## Color and spatial development

The first dance opposes cobalt, scarlet and gold. Its answers open into peacock,
copper and peridot; higher figures move through violet/citron/azure, then
coral and rose. The middle becomes jade, indigo and moon pearl, followed by
plum and copper. Harmonic pressure introduces teal, copper and ruby. The
return transforms the opening into emerald, ruby and citron, then turns
through violet/tangerine/teal and green/ruby/citron as the tempo accelerates.
Violet, gold and scarlet concentrate the Prestissimo and final arrival.

Hue, saturation and value interpolate at phrase boundaries, while real melodic
intervals bend the local hue. Color belongs to the developing music rather
than fixed instruments or a repeating rainbow cycle. Elastic membranes, broad
refraction, fading note afterimages, slower interference, asymmetric fans and
expanding drum pressure fronts share the whole string over time. Transitions
blend moving scenes; the final full-string bloom decays into a ring and true
black. The middle intentionally moves more slowly than the opening and return.

## Reproduction and verification

```sh
.venv/bin/python tools/trepak.py --write-cues
.venv/bin/python tools/trepak.py --soundfont /absolute/path/to/GeneralUser-GS.sf2
.venv/bin/python -m pytest tests/test_trepak.py -q
```

The builder refuses to overwrite an existing destination. The delivered bundle
is `music/out/trepak_chromatic_fireworks`; a preceding draft named
`trepak_fireworks` is retained locally. The final revision uses music_rescore.py
to preserve every draft WAV byte while applying the revised return palette.
The generated MP4 includes the actual stereo soundtrack and 60 fps light score.
Music source, soundfont and animation hashes are recorded in the bundle.

Tests check source-note retention, ties, exact onset alignment through the tempo
ramp, section coverage, deterministic percussion, dynamic contrast, spatial
travel independently of brightness, phrase-wide coverage, six hue sectors,
transformed returns, smooth palette boundaries, 20/100-pixel scaling, the final
explosion and darkness. The rendered PCM peaks at approximately 0.58 full scale;
the largest peak belongs to the final arrival. Numerical checks and preview
inspection do not establish how the speaker or physical LEDs feel in the room.

Playback preserves the saved 100% volume, looping, output device, microphone-off
selection and timing delays. Authored musical cues drive this version; it adds
no room reactivity.
