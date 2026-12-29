#pragma once
#include <Arduino.h>

#if ENABLE_OLED_STATUS
#include <Wire.h>
#include <Adafruit_GFX.h>
#include <Adafruit_SSD1306.h>

#define OLED_WIDTH   128
#define OLED_HEIGHT  64
#define OLED_SDA     21
#define OLED_SCL     22
#define OLED_ADDR    0x3C

static Adafruit_SSD1306 g_oled(OLED_WIDTH, OLED_HEIGHT, &Wire, -1);
static bool g_oledReady = false;
static uint32_t g_lastOledMs = 0;

static void oledStatusInit() {
  Wire.begin(OLED_SDA, OLED_SCL);
  if (g_oled.begin(SSD1306_SWITCHCAPVCC, OLED_ADDR)) {
    g_oledReady = true;
    g_oled.clearDisplay();
    g_oled.setTextColor(SSD1306_WHITE);
    g_oled.setTextSize(1);
    g_oled.setCursor(0, 0);
    g_oled.println(F("IntelliSense-Radar"));
    g_oled.println(F("Stage 3+4 Offline"));
    g_oled.println(F("Init LD2410C..."));
    g_oled.display();
  }
}

static const char* zoneChar(uint8_t s) {
  return (s == 2) ? "OCC" : (s == 1 ? "UNC" : "---");
}

static void oledStatusUpdate(const char* stateStr, uint8_t score, uint16_t distCm,
                             uint8_t zNear, uint8_t zMid, uint8_t zFar,
                             bool uartAlive, uint8_t resCm) {
  if (!g_oledReady) return;
  uint32_t now = millis();
  if (now - g_lastOledMs < 250) return;  // 4 Hz refresh cap
  g_lastOledMs = now;

  g_oled.clearDisplay();
  g_oled.setTextSize(1);
  g_oled.setCursor(0, 0);
  g_oled.print(F("RADAR "));
  g_oled.print(uartAlive ? F("UART") : F("OUT!"));
  g_oled.print(F(" R:"));
  g_oled.print(resCm);
  g_oled.println(F("cm"));

  g_oled.setTextSize(2);
  g_oled.setCursor(0, 12);
  g_oled.println(stateStr);

  g_oled.setTextSize(1);
  g_oled.setCursor(0, 32);
  g_oled.print(F("Score: "));
  g_oled.print(score);
  g_oled.print(F("/100  D:"));
  g_oled.print(distCm);
  g_oled.println(F("cm"));

  g_oled.drawFastHLine(0, 44, 128, SSD1306_WHITE);
  g_oled.setCursor(0, 48);
  g_oled.print(F("N:")); g_oled.print(zoneChar(zNear));
  g_oled.print(F(" M:")); g_oled.print(zoneChar(zMid));
  g_oled.print(F(" F:")); g_oled.print(zoneChar(zFar));
  g_oled.display();
}
#else
static void oledStatusInit() {}
static void oledStatusUpdate(const char*, uint8_t, uint16_t, uint8_t, uint8_t, uint8_t, bool, uint8_t) {}
#endif
