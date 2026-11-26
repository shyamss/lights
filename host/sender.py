#!/usr/bin/env python3
"""Stream LED frames to the ESP32 serial_receiver firmware.

Plain Python 3 + pyserial (portable to Orange Pi 5).

  python3 sender.py                       # rainbow on /dev/ttyUSB0
  python3 sender.py --effect chase --fps 60
  python3 sender.py --effect mymod:myfunc # any f(t, n) -> [(r,g,b)]*n
"""
import argparse
import importlib
import sys
import threading
import time

import serial

MAGIC = bytes([0xAA, 0x55, 0xC3, 0x3C])
NUM_LEDS = 100
KEEPALIVE_S = 0.5  # resend an unchanged frame this often (firmware blanks after 1 s)


def encode(pixels):
    if len(pixels) != NUM_LEDS:
        raise ValueError(f"effect returned {len(pixels)} pixels, need {NUM_LEDS}")
    payload = bytearray(NUM_LEDS * 3)
    for i, (r, g, b) in enumerate(pixels):
        payload[i * 3] = max(0, min(255, int(r)))
        payload[i * 3 + 1] = max(0, min(255, int(g)))
        payload[i * 3 + 2] = max(0, min(255, int(b)))
    return MAGIC + bytes(payload) + bytes([sum(payload) & 0xFF])


def load_effect(spec):
    if ":" in spec:
        mod, fn = spec.split(":", 1)
    else:
        mod, fn = "effects", spec
    return getattr(importlib.import_module(mod), fn)


def reader(ser):
    """Echo firmware status lines (stats, boot messages)."""
    while True:
        try:
            line = ser.readline()
        except (serial.SerialException, TypeError):
            return
        if line:
            print("[esp32]", line.decode(errors="replace").rstrip(), file=sys.stderr)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", default="/dev/ttyUSB0")
    ap.add_argument("--baud", type=int, default=921600)
    ap.add_argument("--fps", type=float, default=60)
    ap.add_argument("--effect", default="rainbow")
    ap.add_argument("--quiet", action="store_true", help="don't echo ESP32 output")
    ap.add_argument("--seconds", type=float, default=0, help="stop after N s (0 = run forever)")
    ap.add_argument("--on-change", action="store_true",
                    help="only send when the frame changes (plus a 0.5 s keep-alive)")
    ap.add_argument("--scale", type=float, default=1.0,
                    help="dim all pixels by this factor (0-1), on top of firmware brightness")
    ap.add_argument("--skip", type=int, default=0,
                    help="keep the first N pixels black; effect drives the remaining pixels")
    args = ap.parse_args()

    effect = load_effect(args.effect)
    # dsrdtr/rtscts off and lines deasserted so opening the port doesn't reset
    # the ESP32 into the bootloader via the auto-reset circuit.
    ser = serial.Serial()
    ser.port, ser.baudrate, ser.timeout = args.port, args.baud, 0.5
    ser.dtr = False
    ser.rts = False
    ser.open()
    if not args.quiet:
        threading.Thread(target=reader, args=(ser,), daemon=True).start()

    period = 1.0 / args.fps
    t0 = time.monotonic()
    next_t = t0
    last_frame, last_sent = None, 0.0
    try:
        while not args.seconds or time.monotonic() - t0 < args.seconds:
            now = time.monotonic()
            pixels = [(0, 0, 0)] * args.skip + list(effect(now - t0, NUM_LEDS - args.skip))
            if args.scale < 1.0:
                k = max(0.0, args.scale)
                pixels = [(r * k, g * k, b * k) for r, g, b in pixels]
            frame = encode(pixels)
            # Optional: skip unchanged frames (keep-alive stays under the 1 s blank timeout).
            if not args.on_change or frame != last_frame or now - last_sent >= KEEPALIVE_S:
                ser.write(frame)
                last_frame, last_sent = frame, now
            next_t += period
            sleep = next_t - time.monotonic()
            if sleep > 0:
                time.sleep(sleep)
            else:
                next_t = time.monotonic()  # fell behind; don't try to catch up
    except KeyboardInterrupt:
        pass
    finally:
        ser.write(encode([(0, 0, 0)] * NUM_LEDS))
        ser.flush()
        ser.close()


if __name__ == "__main__":
    main()
