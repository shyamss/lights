"""lightsd: control plane for the ESP32 WS2811 frame sink.

The Pi renders animations (sandboxed Python modules) and streams frames to the
ESP32 over USB serial. See docs/ANIMATION_SDK.md for the animation contract.
"""

NUM_LEDS = 100
