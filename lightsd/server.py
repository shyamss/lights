"""lightsd entry point: python3 -m lightsd.server [--config PATH] [--no-serial] [--synthetic-audio]"""
from __future__ import annotations

import argparse
import logging

import uvicorn

from .api import create_app
from .audio import make_audio, source_from_spec
from .config import Config, load_or_create_token
from .engine import Engine
from .library import Library


def main():
    ap = argparse.ArgumentParser(description="LED control plane daemon")
    ap.add_argument("--config", default=None, help="JSON config file (see lightsd/config.py)")
    ap.add_argument("--no-serial", action="store_true", help="run without the ESP32 (preview only)")
    ap.add_argument("--synthetic-audio", action="store_true", help="fake 120 BPM music instead of a mic")
    ap.add_argument("--port", type=int, default=None, help="override API port")
    args = ap.parse_args()

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(levelname)s %(message)s")
    cfg = Config.load(args.config)
    if args.no_serial:
        cfg.serial_port = None
    if args.synthetic_audio:
        cfg.audio["synthetic"] = True
    if args.port:
        cfg.api_port = args.port

    token = load_or_create_token(cfg.token_file)
    library = Library(cfg.animations_dir)
    engine = Engine(cfg, library, make_audio(cfg.audio), audio_factory=lambda spec: source_from_spec(cfg, spec))
    engine.start()
    logging.getLogger("lightsd").info("API on %s:%d (token in %s)", cfg.api_host, cfg.api_port, cfg.token_file)
    try:
        uvicorn.run(create_app(engine, library, token), host=cfg.api_host, port=cfg.api_port, log_level="warning")
    finally:
        engine.stop()


if __name__ == "__main__":
    main()
