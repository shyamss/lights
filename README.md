# Lights

AI-animated LED string: 100 WS2811 pixels on an ESP32, driven by an Orange Pi 3 LTS.

Named, independent branch layouts are supported in the composer SDK, sandbox,
controller, previews and music rescorer. The current wiring remains one branch;
see [Branch layouts](docs/BRANCH_LAYOUTS.md) for configuration and firmware profiles.

- `serial_receiver/` — ESP32 firmware (FastLED frame sink with power/brightness caps and fallback animations).
- `lightsd/` — Pi daemon: renders Python animations at 60 fps in a sandbox, hot-loads new ones, audio
  analysis from the onboard mic or an MP3 (FFT bands, aubio onsets, madmom beat tracking); HTTP API + `lights` CLI.
- `animations/` — one file per design; contract and SDK in `docs/ANIMATION_SDK.md`.
- `site/` — lights.algoluna.com (Cloudflare Worker + D1): request queue, what's showing, past designs with simulated clips.
- `tools/` — site queue/publish tool, beat-tracking analysis and benchmarks.
- `lightsd/music/` — scored audio/light playback with sampled reactive overlays; build a calm
  default piece with `tools/music_build.py`. Operation and design: `docs/MUSIC_PLAYER.md`.
  Use `tools/music_rescore.py` to author independent visual scores over approved music.
- `.claude/skills/compose-display/` — the complete music, visual-score, and reactivity
  workflow; invoke as `$compose-display`. `lights-requests` covers queue and gallery operations.
- `deploy/` — Pi install script and systemd units (incl. the AC200 onboard-mic workaround).
- `tests/` — `pytest tests/`; site tests: `cd site && npm test`.

## License

[MIT](LICENSE), except the third-party sheet music in `music/scores/`, which keeps its own terms:
see the attribution files there. Most of it is public domain or CC0; the Pachelbel engraving is
CC BY 4.0. Displays built from Saraga recordings (`tools/raga_recording_loops.py`) are limited to
noncommercial use by the recordings' CC BY-NC 4.0 license; the recordings are not included here.
