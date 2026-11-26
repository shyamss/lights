# Lights

AI-animated LED string: 100 WS2811 pixels on an ESP32, driven by an Orange Pi 3 LTS.

- `serial_receiver/` — ESP32 firmware (FastLED frame sink with power/brightness caps and fallback animations).
- `lightsd/` — Pi daemon: renders Python animations at 60 fps in a sandbox, hot-loads new ones, audio
  analysis from the onboard mic or an MP3 (FFT bands, aubio onsets, madmom beat tracking); HTTP API + `lights` CLI.
- `animations/` — one file per design; contract and SDK in `docs/ANIMATION_SDK.md`.
- `site/` — lights.algoluna.com (Cloudflare Worker + D1): request queue, what's showing, past designs with simulated clips.
- `tools/` — site queue/publish tool, beat-tracking analysis and benchmarks.
- `deploy/` — Pi install script and systemd units (incl. the AC200 onboard-mic workaround).
- `tests/` — `pytest tests/`; site tests: `cd site && npm test`.
