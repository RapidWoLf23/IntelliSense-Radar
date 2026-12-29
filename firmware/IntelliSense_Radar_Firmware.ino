/*
 * IntelliSense Radar - ESP32 / LD2410 firmware
 *
 * Sends one JSON object per line over USB serial at 115200 baud so that the
 * Python dashboard's serial_reader.py can consume the readings.
 *
 * Hardware (classic ESP32 Dev Module):
 *   LD2410 TX  -> ESP32 GPIO16 (RX2)
 *   LD2410 RX  -> ESP32 GPIO17 (TX2)  [optional for receive-only monitoring]
 *   LD2410 OUT -> ESP32 GPIO26        [diagnostic/fallback status only]
 *   LD2410 GND -> ESP32 GND
 *   LD2410 VCC -> regulated 5 V supply (check your module's requirements)
 *
 * IMPORTANT:
 * - LD2410 UART default is 256000 baud. Change LD2410_BAUD if reconfigured.
 * - GPIO16/17 may be unavailable on ESP32-WROVER boards with PSRAM.
 * - This sketch reports basic target data. Gate-energy arrays are emitted as
 *   null because engineering-mode configuration is not enabled here.
 * - Verify wiring and test with your exact board/sensor before relying on it.
 */

#include <Arduino.h>

// ------------------------- User configuration ------------------------------
static constexpr int PIN_LD_RX  = 16;  // ESP32 receives from LD2410 TX
static constexpr int PIN_LD_TX  = 17;  // ESP32 transmits to LD2410 RX
static constexpr int PIN_LD_OUT = 26;  // LD2410 OUT signal
static constexpr uint32_t USB_BAUD = 115200;
static constexpr uint32_t LD2410_BAUD = 256000;
static constexpr uint32_t STATUS_INTERVAL_MS = 3000;

HardwareSerial LD2410(2);

// LD2410 normal report frame markers.
static const uint8_t FRAME_HEADER[] = {0xF4, 0xF3, 0xF2, 0xF1};
static const uint8_t FRAME_TAIL[]   = {0xF8, 0xF7, 0xF6, 0xF5};
static constexpr size_t MAX_PAYLOAD = 64;

uint8_t payload[MAX_PAYLOAD];
size_t payloadLength = 0;
uint8_t headerMatch = 0;
uint8_t tailMatch = 0;
bool receivingPayload = false;
uint16_t expectedPayloadLength = 0;
uint32_t rxBytes = 0;
uint32_t sequenceNumber = 0;
uint32_t lastFrameMs = 0;
uint32_t lastStatusMs = 0;

static uint16_t readLE16(const uint8_t *p) {
  return static_cast<uint16_t>(p[0]) |
         (static_cast<uint16_t>(p[1]) << 8);
}

static void printNullableGates() {
  // The standard report does not contain per-gate engineering values.
  Serial.print(F("\"gate_move\":null,\"gate_stat\":null"));
}

static void emitReading(const uint8_t *p, size_t n) {
  // Standard LD2410 target report: 13-byte payload beginning with 0x02.
  // Layout after the report type:
  // state, moving distance (LE), moving energy,
  // stationary distance (LE), stationary energy, detection distance (LE),
  // max moving gate, max stationary gate, distance-resolution indicator.
  if (n < 13 || p[0] != 0x02) return;

  const uint8_t targetState = p[1] & 0x03;
  const bool moving = (targetState == 1 || targetState == 3);
  const bool stationary = (targetState == 2 || targetState == 3);

  const uint16_t moveDistance = readLE16(&p[2]);
  const uint8_t moveEnergy = p[4];
  const uint16_t stationaryDistance = readLE16(&p[5]);
  const uint8_t stationaryEnergy = p[7];
  const uint16_t detectionDistance = readLE16(&p[8]);

  const int outValue = digitalRead(PIN_LD_OUT) == HIGH ? 1 : 0;

  Serial.print('{');
  Serial.print(F("\"t_ms\":")); Serial.print(millis());
  Serial.print(F(",\"ms\":")); Serial.print(millis());
  Serial.print(F(",\"seq\":")); Serial.print(++sequenceNumber);
  Serial.print(F(",\"fw\":\"IntelliSense-Radar-ESP32-1.0\""));
  Serial.print(F(",\"moving\":")); Serial.print(moving ? 1 : 0);
  Serial.print(F(",\"stationary\":")); Serial.print(stationary ? 1 : 0);
  Serial.print(F(",\"move_dist\":")); Serial.print(moving ? moveDistance : 0);
  Serial.print(F(",\"move_energy\":")); Serial.print(moving ? moveEnergy : 0);
  Serial.print(F(",\"stat_dist\":")); Serial.print(stationary ? stationaryDistance : 0);
  Serial.print(F(",\"stat_energy\":")); Serial.print(stationary ? stationaryEnergy : 0);
  Serial.print(F(",\"detect_dist\":")); Serial.print(detectionDistance);
  Serial.print(F(",\"out\":")); Serial.print(outValue);
  Serial.print(F(",\"res_cm\":75,\"eng\":0,"));
  printNullableGates();
  Serial.println('}');
}

static bool tailByteMatches(uint8_t b) {
  if (b == FRAME_TAIL[tailMatch]) {
    ++tailMatch;
    if (tailMatch == sizeof(FRAME_TAIL)) {
      tailMatch = 0;
      return true;
    }
  } else {
    tailMatch = (b == FRAME_TAIL[0]) ? 1 : 0;
  }
  return false;
}

static void resetFrameParser() {
  receivingPayload = false;
  expectedPayloadLength = 0;
  payloadLength = 0;
  headerMatch = 0;
  tailMatch = 0;
}

static void consumeSensorByte(uint8_t b) {
  ++rxBytes;

  if (!receivingPayload) {
    if (b == FRAME_HEADER[headerMatch]) {
      ++headerMatch;
      if (headerMatch == sizeof(FRAME_HEADER)) {
        receivingPayload = true;
        headerMatch = 0;
        payloadLength = 0;
        expectedPayloadLength = 0;
        tailMatch = 0;
      }
    } else {
      headerMatch = (b == FRAME_HEADER[0]) ? 1 : 0;
    }
    return;
  }

  // The first two bytes after the header are the little-endian payload size.
  if (payloadLength < 2) {
    payload[payloadLength++] = b;
    if (payloadLength == 2) {
      expectedPayloadLength = readLE16(payload);
      if (expectedPayloadLength == 0 || expectedPayloadLength > MAX_PAYLOAD) {
        resetFrameParser();
      }
    }
    return;
  }

  if (payloadLength < expectedPayloadLength + 2) {
    payload[payloadLength++] = b;
    return;
  }

  // Four tail bytes follow the declared payload.
  if (tailByteMatches(b)) {
    const size_t dataLength = expectedPayloadLength;
    // payload[0..1] contain length; actual report begins at payload[2].
    emitReading(&payload[2], dataLength);
    lastFrameMs = millis();
    resetFrameParser();
  }
}

static void emitNoDataStatus() {
  const int outValue = digitalRead(PIN_LD_OUT) == HIGH ? 1 : 0;
  Serial.print(F("{\"status\":\"no_ld2410_data\",\"rx_bytes\":"));
  Serial.print(rxBytes);
  Serial.print(F(",\"baud\":"));
  Serial.print(LD2410_BAUD);
  Serial.print(F(",\"out\":"));
  Serial.print(outValue);
  Serial.println('}');
}

void setup() {
  pinMode(PIN_LD_OUT, INPUT);
  Serial.begin(USB_BAUD);
  LD2410.begin(LD2410_BAUD, SERIAL_8N1, PIN_LD_RX, PIN_LD_TX);

  delay(300);
  Serial.println(F("IntelliSense Radar ESP32 firmware started"));
  Serial.println(F("Waiting for LD2410 data..."));
  lastFrameMs = millis();
  lastStatusMs = millis();
}

void loop() {
  while (LD2410.available() > 0) {
    consumeSensorByte(static_cast<uint8_t>(LD2410.read()));
  }

  const uint32_t now = millis();
  if (now - lastStatusMs >= STATUS_INTERVAL_MS) {
    lastStatusMs = now;
    if (now - lastFrameMs >= STATUS_INTERVAL_MS) {
      emitNoDataStatus();
    }
  }
}
