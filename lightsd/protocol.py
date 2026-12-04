"""Wire protocol between the Pi and the ESP32 serial_receiver firmware.

Frame packet (host -> ESP32):
    AA 55 C3 3C | 3*N bytes RGB | checksum = sum(RGB) & 0xFF

N is the total across named branches. The host applies each branch's direction;
firmware routes contiguous branch ranges to their configured pins. The wire
format is unchanged. New firmware reports pixels and a wiring fingerprint in
ready/stats messages so mismatched multi-output profiles can be rejected.

Control packet (host -> ESP32):
    AA 55 C3 3D | type (1) | len (1) | payload (len) | checksum = sum(type, len, payload) & 0xFF

Control types:
    0x01 SET_FALLBACK  payload: mode (0 = off, 1 = rainbow, 2 = warm_breathe); stored in NVS
"""
from __future__ import annotations

import numpy as np

FRAME_MAGIC = bytes([0xAA, 0x55, 0xC3, 0x3C])
CTRL_MAGIC = bytes([0xAA, 0x55, 0xC3, 0x3D])

CTRL_SET_FALLBACK = 0x01
FALLBACK_MODES = {"off": 0, "rainbow": 1, "warm_breathe": 2}


def to_rgb_bytes(pixels, n: int) -> bytes:
    """Normalize an animation's output to exactly n*3 clamped bytes.

    Accepts a list/tuple of (r, g, b) or a numpy array of shape (n, 3).
    Raises ValueError if the shape is wrong.
    """
    arr = np.asarray(pixels, dtype=np.float64)
    if arr.shape != (n, 3):
        raise ValueError(f"render() returned shape {arr.shape}, expected ({n}, 3)")
    if not np.all(np.isfinite(arr)):
        raise ValueError("render() returned NaN or infinite values")
    return np.clip(np.rint(arr), 0, 255).astype(np.uint8).tobytes()


def encode_frame(rgb: bytes) -> bytes:
    """Wrap already-normalized RGB bytes in a frame packet."""
    return FRAME_MAGIC + rgb + bytes([sum(rgb) & 0xFF])


def encode(pixels, n: int) -> bytes:
    """Convenience: normalize pixels and build a frame packet."""
    return encode_frame(to_rgb_bytes(pixels, n))


def encode_control(ctype: int, payload: bytes = b"") -> bytes:
    if len(payload) > 255:
        raise ValueError("control payload too long")
    body = bytes([ctype, len(payload)]) + payload
    return CTRL_MAGIC + body + bytes([sum(body) & 0xFF])


def set_fallback(mode: str) -> bytes:
    if mode not in FALLBACK_MODES:
        raise ValueError(f"unknown fallback mode {mode!r}; choose from {sorted(FALLBACK_MODES)}")
    return encode_control(CTRL_SET_FALLBACK, bytes([FALLBACK_MODES[mode]]))
