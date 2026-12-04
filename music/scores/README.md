# Clair de lune

Claude Debussy, *Suite bergamasque*, L.75, III: Clair de lune (1905).
Public-domain score and typesetting, maintained by Keith OHara, Mutopia reference
Mutopia-2010/12/21-1778. Source edition: E. Fromont, 1905.

Downloaded from:
https://www.mutopiaproject.org/ftp/DebussyC/L75/debussy_Ste_Bergamesq_Clair/

The `.ly` source declares `license = "Public Domain"` and explicitly places the
typesetting in the public domain. The accompanying LilyPond-generated `.mid`
contains score events, not a recorded performance. Both are retained here for
reproducibility and attribution.

`tools/clair_fireflies.py` renders a new solo-piano performance from these notes
at dotted-quarter = 48, with restrained dynamics and a light room tail. It does
not reproduce a commercial recording. MIDI parsing requires the development
package `mido` (`.venv/bin/pip install mido`); no parser runs on the controller.
