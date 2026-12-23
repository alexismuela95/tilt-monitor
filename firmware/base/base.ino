// The base: receives the messages by radio and passes them to the computer by USB.
// It does not have the key, so it cannot read or change them.
//
// Board: Heltec WiFi LoRa 32 V3. Connect the antenna before supplying power.
#include <heltec_unofficial.h>
#include "radio_settings.h"

volatile bool arrived = false;
uint32_t received = 0;

void IRAM_ATTR on_message() { arrived = true; }

void show(const String &a, const String &b, const String &c) {
  display.clear();
  display.setFont(ArialMT_Plain_10);
  display.drawString(0, 0, a);
  display.drawString(0, 20, b);
  display.drawString(0, 40, c);
  display.display();
}

void setup() {
  heltec_ve(true);
  delay(50);
  heltec_setup();
  start_radio();
  radio.setDio1Action(on_message);
  RADIOLIB_OR_HALT(radio.startReceive());
  show("BASE", "Waiting for messages", "");
}

void loop() {
  heltec_loop();
  if (!arrived) return;
  arrived = false;
  uint8_t message[MESSAGE_SIZE];
  size_t size = radio.getPacketLength();
  int state = radio.readData(message, size < sizeof(message) ? size : sizeof(message));
  float rssi = radio.getRSSI(), snr = radio.getSNR();
  if (radio.startReceive() != RADIOLIB_ERR_NONE) ESP.restart();  // never stay deaf in silence
  if (state != RADIOLIB_ERR_NONE || size != MESSAGE_SIZE) return;  // damaged, or from another system

  // P,message in hexadecimal,strength of the signal,quality of the signal
  Serial.print("P,");
  for (uint8_t b : message) Serial.printf("%02x", b);
  Serial.printf(",%.0f,%.1f\n", rssi, snr);
  show("Messages: " + String(++received), "Signal: " + String(rssi, 0) + " dBm", "Encrypted: only the computer reads them");
}
