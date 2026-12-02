// USB-serial frame receiver for 100 WS2811 pixels (lightsd frame sink).
// Current wiring: two 50-pixel strings chained on GPIO16 (GPIO17 unused).
//
// Frame packet (host -> ESP32):
//   AA 55 C3 3C | 300 bytes RGB (pixel 0..99) | checksum = sum(RGB) & 0xFF
// Control packet (host -> ESP32):
//   AA 55 C3 3D | type | len | payload[len] | checksum = sum(type, len, payload) & 0xFF
//   type 0x01 SET_FALLBACK, payload[0] = 0 off, 1 rainbow, 2 warm_breathe (saved in NVS)
// Pixels 0..LEDS_A-1 go out PIN_A, the rest out PIN_B.
//
// Bad checksum -> packet dropped, parser resyncs on the next magic.
// No valid frame for IDLE_TIMEOUT_MS -> built-in fallback animation (or dark if "off").
// Every 5 s prints "stats frames=N bad=M fallback=F idle=0|1" over serial.
#include <FastLED.h>
#include <Preferences.h>

#define NUM_LEDS 100
#ifndef LEDS_A
#define LEDS_A 100        // pixels on PIN_A (chained strings); set 50 for one string per pin
#endif
#define LEDS_B (NUM_LEDS - LEDS_A)
#define PIN_A 16
#define PIN_B 17
#define COLOR_ORDER RGB   // set from ws2811_test results
#define BRIGHTNESS 255    // full; the 5 A power limit in setup() still caps total current
#define BAUD 921600
#define IDLE_TIMEOUT_MS 1000

enum Fallback : uint8_t { FB_OFF = 0, FB_RAINBOW = 1, FB_WARM_BREATHE = 2, FB_COUNT };
static const char *FB_NAMES[] = {"off", "rainbow", "warm_breathe"};

static const uint8_t MAGIC_PREFIX[3] = {0xAA, 0x55, 0xC3};
static const uint8_t KIND_FRAME = 0x3C, KIND_CTRL = 0x3D;
static const uint8_t CTRL_SET_FALLBACK = 0x01;
static const size_t PAYLOAD = NUM_LEDS * 3;

CRGB leds[NUM_LEDS];
uint8_t buf[PAYLOAD];
uint8_t ctrlBuf[256];
Preferences prefs;

enum State { MAGIC_WAIT, FRAME_PAYLOAD, FRAME_SUM, CTRL_TYPE, CTRL_LEN, CTRL_PAYLOAD, CTRL_SUM };
State state = MAGIC_WAIT;
size_t magicPos = 0, payloadPos = 0;
uint8_t sum = 0, ctrlType = 0, ctrlLen = 0;

uint32_t lastFrameMs = 0, lastStatsMs = 0, lastFallbackMs = 0;
uint32_t frames = 0, bad = 0;
bool idle = true;
uint8_t fallbackMode = FB_RAINBOW;

void setup() {
  Serial.setRxBufferSize(4096);
  Serial.begin(BAUD);
  prefs.begin("lights", false);
  fallbackMode = prefs.getUChar("fallback", FB_RAINBOW);
  if (fallbackMode >= FB_COUNT) fallbackMode = FB_RAINBOW;
  FastLED.addLeds<WS2811, PIN_A, COLOR_ORDER>(leds, LEDS_A);
  if (LEDS_B > 0) FastLED.addLeds<WS2811, PIN_B, COLOR_ORDER>(leds + LEDS_A, LEDS_B);
  FastLED.setMaxPowerInVoltsAndMilliamps(5, 5000);
  FastLED.setBrightness(BRIGHTNESS);
  FastLED.clear(true);
  Serial.printf("\nserial_receiver ready fallback=%s A=%d B=%d\n", FB_NAMES[fallbackMode], LEDS_A, LEDS_B);
}

void frameDone() {
  for (size_t i = 0; i < NUM_LEDS; i++) {
    leds[i].setRGB(buf[i * 3], buf[i * 3 + 1], buf[i * 3 + 2]);
  }
  FastLED.show();
  frames++;
  lastFrameMs = millis();
  idle = false;
}

void controlDone() {
  if (ctrlType == CTRL_SET_FALLBACK && ctrlLen >= 1 && ctrlBuf[0] < FB_COUNT) {
    fallbackMode = ctrlBuf[0];
    prefs.putUChar("fallback", fallbackMode);
    if (idle && fallbackMode == FB_OFF) FastLED.clear(true);
    Serial.printf("fallback=%s\n", FB_NAMES[fallbackMode]);
  }
}

void feed(uint8_t b) {
  switch (state) {
    case MAGIC_WAIT:
      if (magicPos < 3) {
        if (b == MAGIC_PREFIX[magicPos]) magicPos++;
        else magicPos = (b == MAGIC_PREFIX[0]) ? 1 : 0;
      } else {  // 4th byte selects the packet kind
        magicPos = 0;
        sum = 0;
        if (b == KIND_FRAME) { state = FRAME_PAYLOAD; payloadPos = 0; }
        else if (b == KIND_CTRL) state = CTRL_TYPE;
        else if (b == MAGIC_PREFIX[0]) magicPos = 1;
      }
      break;
    case FRAME_PAYLOAD:
      buf[payloadPos++] = b;
      sum += b;
      if (payloadPos == PAYLOAD) state = FRAME_SUM;
      break;
    case FRAME_SUM:
      if (b == sum) frameDone(); else bad++;
      state = MAGIC_WAIT;
      break;
    case CTRL_TYPE:
      ctrlType = b; sum += b; state = CTRL_LEN;
      break;
    case CTRL_LEN:
      ctrlLen = b; sum += b; payloadPos = 0;
      state = ctrlLen ? CTRL_PAYLOAD : CTRL_SUM;
      break;
    case CTRL_PAYLOAD:
      ctrlBuf[payloadPos++] = b; sum += b;
      if (payloadPos == ctrlLen) state = CTRL_SUM;
      break;
    case CTRL_SUM:
      if (b == sum) controlDone(); else bad++;
      state = MAGIC_WAIT;
      break;
  }
}

// Built-in animations shown while the host sends nothing (~50 fps, half brightness).
void renderFallback(uint32_t now) {
  if (now - lastFallbackMs < 20) return;
  lastFallbackMs = now;
  switch (fallbackMode) {
    case FB_RAINBOW:
      fill_rainbow(leds, NUM_LEDS, now / 40, 255 / NUM_LEDS + 1);
      nscale8_video(leds, NUM_LEDS, 128);
      break;
    case FB_WARM_BREATHE: {
      uint8_t v = 20 + scale8(ease8InOutCubic(beatsin8(8)), 108);
      fill_solid(leds, NUM_LEDS, CRGB(255, 110, 20));
      nscale8_video(leds, NUM_LEDS, v);
      break;
    }
    default:
      return;  // off: stay dark (cleared when going idle)
  }
  FastLED.show();
}

void loop() {
  int n;
  while ((n = Serial.available()) > 0) {
    uint8_t chunk[256];
    n = Serial.readBytes(chunk, min(n, (int)sizeof(chunk)));
    for (int i = 0; i < n; i++) feed(chunk[i]);
  }

  uint32_t now = millis();
  if (!idle && now - lastFrameMs > IDLE_TIMEOUT_MS) {
    idle = true;
    FastLED.clear(true);
  }
  if (idle && now > IDLE_TIMEOUT_MS) renderFallback(now);

  if (now - lastStatsMs > 5000) {
    lastStatsMs = now;
    Serial.printf("stats frames=%u bad=%u fallback=%s idle=%d\n", frames, bad, FB_NAMES[fallbackMode], idle);
  }
}
