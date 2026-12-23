// The node: measures the tilt, encrypts it and sends it by radio.
//
// Board: Heltec WiFi LoRa 32 V3. Sensor: GY-521 (SDA to GPIO 2, SCL to GPIO 4, VCC to 3V3, GND to GND).
// Connect the antenna before supplying power. Create key.h first: python -m station key
//
// Button PRG: 1 click sets the zero of the screen, 2 clicks change its limit. They do not change the data that is sent.
#include <heltec_unofficial.h>
#include <Preferences.h>
#include <Wire.h>
#include <math.h>
#include "key.h"
#include "payload.h"
#include "radio_settings.h"
#include "seal.h"

static const uint8_t NODE = 1;
static const uint32_t EVERY_MS = 10000;  // for the tests. In the field, 10 minutes or more
static const int SAMPLES = 100;
static const float STILL_G = 0.02f;      // more spread than this means that the sensor was moving
static const uint8_t RECENT = 6;         // messages marked after each start, in case the first one is lost
static const uint8_t STARTED = 1, MOVING = 2, SENSOR_ERROR = 4;

Preferences memory;
psa_key_id_t key = 0;
uint32_t counter = 0, reserved = 0, last_sent = 0;
uint8_t sensor = 0, sent = 0;
bool first = true;

static const float LIMITS[] = {5, 10, 2, 1};
int limit = 0, radio_state = 0;
float screen_x = 0, screen_y = 0, zero_x = 0, zero_y = 0;

// The counter must never repeat, not even after a power cut. It is reserved in groups of 256,
// so the memory is written once every 256 messages.
bool next_counter() {
  if (counter + 1 >= reserved) {
    if (counter > 0xFFFFFFFF - 512) return false;
    reserved = counter + 257;
    if (memory.putUInt("counter", reserved) != 4) return false;
  }
  counter++;
  return true;
}

bool read_bytes(uint8_t address, uint8_t *data, uint8_t size) {
  Wire1.beginTransmission(sensor);
  Wire1.write(address);
  if (Wire1.endTransmission(false) != 0) return false;
  if (Wire1.requestFrom(sensor, size) != size) return false;
  for (uint8_t i = 0; i < size; i++) data[i] = Wire1.read();
  return true;
}

bool write_byte(uint8_t address, uint8_t value) {
  Wire1.beginTransmission(sensor);
  Wire1.write(address);
  Wire1.write(value);
  return Wire1.endTransmission() == 0;
}

bool find_sensor() {
  for (uint8_t address : {0x68, 0x69}) {
    sensor = address;
    uint8_t who = 0;
    if (read_bytes(0x75, &who, 1) && (who == 0x68 || (who >= 0x70 && who <= 0x73)))
      if (write_byte(0x6B, 0) && write_byte(0x1C, 0) && write_byte(0x1A, 3)) return true;  // awake, 2 g, internal filter
  }
  sensor = 0;
  return false;
}

bool acceleration(float *a) {
  uint8_t b[6];
  if (!read_bytes(0x3B, b, 6)) return false;
  for (int i = 0; i < 3; i++) a[i] = (int16_t)(b[2 * i] << 8 | b[2 * i + 1]) / 16384.0f;
  return true;
}

// The direction of gravity gives the two tilts. Only valid if the sensor is still.
void tilts(const float *a, float &x, float &y) {
  x = atan2f(a[0], sqrtf(a[1] * a[1] + a[2] * a[2])) * 180 / PI;
  y = atan2f(a[1], sqrtf(a[0] * a[0] + a[2] * a[2])) * 180 / PI;
}

bool measure(float &tilt_x, float &tilt_y, bool &moving) {
  if (!sensor && !find_sensor()) return false;
  float sum[3] = {0}, squares[3] = {0};
  for (int n = 0; n < SAMPLES; n++) {
    float g[3];
    if (!acceleration(g)) { sensor = 0; return false; }
    for (int i = 0; i < 3; i++) { sum[i] += g[i]; squares[i] += g[i] * g[i]; }
    delay(5);
  }
  float a[3];
  moving = false;
  for (int i = 0; i < 3; i++) {
    a[i] = sum[i] / SAMPLES;
    if (sqrtf(fmaxf(squares[i] / SAMPLES - a[i] * a[i], 0)) > STILL_G) moving = true;
  }
  if (a[0] == 0 && a[1] == 0 && a[2] == 0) { sensor = 0; return false; }
  tilts(a, tilt_x, tilt_y);
  return true;
}

void show(const String &a, const String &b, const String &c, const String &d) {
  const String *lines[] = {&a, &b, &c, &d};
  display.clear();
  display.setFont(ArialMT_Plain_10);
  for (int i = 0; i < 4; i++) display.drawString(0, 15 * i, *lines[i]);
  display.display();
}

// The level on the screen moves all the time. The messages are sent every EVERY_MS.
void draw_level() {
  float a[3], x, y;
  if (!sensor || !acceleration(a)) { sensor = 0; return show("The sensor does not answer", "SDA 2, SCL 4", "Check the cables", ""); }
  tilts(a, x, y);
  screen_x += 0.2f * (x - screen_x);
  screen_y += 0.2f * (y - screen_y);
  if (button.isSingleClick()) { zero_x = screen_x; zero_y = screen_y; }
  if (button.isDoubleClick()) limit = (limit + 1) % 4;
  x = screen_x - zero_x;
  y = screen_y - zero_y;
  float total = sqrtf(x * x + y * y), scale = 14 / LIMITS[limit];
  float inside = total * scale > 24 ? 24 / (total * scale) : 1;

  display.clear();
  display.drawCircle(32, 32, 28);
  display.drawCircle(32, 32, 14);  // the limit
  display.drawLine(29, 32, 35, 32);
  display.drawLine(32, 29, 32, 35);
  display.fillCircle(32 + (int)(x * scale * inside), 32 - (int)(y * scale * inside), 4);
  display.setFont(ArialMT_Plain_10);
  display.drawString(68, 0, "x " + String(x, 1));
  display.drawString(68, 11, "y " + String(y, 1));
  display.setFont(ArialMT_Plain_16);
  display.drawString(68, 22, String(total, 1) + "°");
  display.setFont(ArialMT_Plain_10);
  display.drawString(68, 41, "Limit " + String((int)LIMITS[limit]));
  if (radio_state != RADIOLIB_ERR_NONE) display.drawString(68, 52, "Radio " + String(radio_state));
  else if (total <= LIMITS[limit]) display.drawString(68, 52, "OK");
  else if (millis() % 1000 < 500) {
    display.fillRect(66, 52, 62, 12);
    display.setColor(BLACK);
    display.drawString(68, 52, "ALERT");
    display.setColor(WHITE);
  }
  display.display();
}

void stop(const char *reason) {
  Serial.println(reason);
  show("NODE STOPPED", reason, "", "");
  while (true) delay(1000);
}

void setup() {
  heltec_ve(true);  // power of the screen
  delay(50);
  heltec_setup();
  if (!seal_works()) stop("Encryption test failed");
  key = open_key(KEY);
  if (!key) stop("The key is not valid");
  if (!memory.begin("node", false)) stop("Memory not available");
  counter = reserved = memory.getUInt("counter", 0);
  Wire1.begin(2, 4, 100000);
  start_radio();
  Serial.println("Encryption test passed");
}

void loop() {
  heltec_loop();
  if (!first && millis() - last_sent < EVERY_MS) {
    draw_level();
    delay(20);
    return;
  }
  last_sent = millis();
  first = false;

  float x = 0, y = 0;
  bool moving = false, ok = measure(x, y, moving);
  uint8_t flags = (sent < RECENT ? STARTED : 0) | (moving ? MOVING : 0) | (ok ? 0 : SENSOR_ERROR);
  int32_t battery = i32_clamp((int32_t)(heltec_vbat() * 1000), 0, 5000);
  Payload payload = pack(i32_clamp(lroundf(x * 100), -9000, 9000), i32_clamp(lroundf(y * 100), -9000, 9000), battery, flags);

  uint8_t message[MESSAGE_SIZE];
  if (!next_counter()) stop("The counter was not saved");
  if (!seal(key, NODE, counter, payload.data.data, message)) stop("Encryption failed");
  uint32_t begin = millis();
  radio_state = radio.transmit(message, MESSAGE_SIZE);
  uint32_t air = millis() - begin;
  if (radio_state == RADIOLIB_ERR_NONE && sent < RECENT) sent++;

  Serial.printf("counter %lu, x %.2f, y %.2f, flags %u, radio %d, %lu ms\n", (unsigned long)counter, x, y, flags, radio_state, (unsigned long)air);
}
