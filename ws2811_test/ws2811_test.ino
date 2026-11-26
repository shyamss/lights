// WS2811 test: two 50-pixel strings on GPIO16 / GPIO17.
// Prints R/G/B check to serial (115200), then runs a rainbow at ~60 fps.
#include <FastLED.h>

#define NUM_PER_STRING 50
#define PIN_A 16
#define PIN_B 17
#define COLOR_ORDER RGB   // try GRB / BRG if colors are wrong
#define BRIGHTNESS 80     // <= 80/255, don't raise without asking

CRGB leds[NUM_PER_STRING * 2];

void showSolid(const CRGB &c, const char *name) {
  fill_solid(leds, NUM_PER_STRING * 2, c);
  FastLED.show();
  Serial.printf("Showing %s (should look %s)\n", name, name);
  delay(1000);
}

void setup() {
  Serial.begin(115200);
  delay(200);
  FastLED.addLeds<WS2811, PIN_A, COLOR_ORDER>(leds, NUM_PER_STRING);
  FastLED.addLeds<WS2811, PIN_B, COLOR_ORDER>(leds + NUM_PER_STRING, NUM_PER_STRING);
  FastLED.setMaxPowerInVoltsAndMilliamps(5, 5000);
  FastLED.setBrightness(BRIGHTNESS);
  FastLED.clear(true);

  Serial.println("\nws2811_test start");
  for (int i = 0; i < 3; i++) {
    showSolid(CRGB::Red, "RED");
    showSolid(CRGB::Green, "GREEN");
    showSolid(CRGB::Blue, "BLUE");
  }
  Serial.println("Rainbow");
}

void loop() {
  static uint8_t hue = 0;
  fill_rainbow(leds, NUM_PER_STRING * 2, hue++, 255 / (NUM_PER_STRING * 2) + 1);
  FastLED.show();
  delay(16);  // ~60 fps
}
