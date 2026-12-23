// The same settings in the node and in the base. The frequency and the power depend on the country.
#pragma once
static const float FREQUENCY_MHZ = 915.0f;
static const float BANDWIDTH_KHZ = 125.0f;
static const int SPREADING = 9, CODING = 7, POWER_DBM = 14;
static const int MESSAGE_SIZE = 20;

static void start_radio() {
  RADIOLIB_OR_HALT(radio.begin());
  RADIOLIB_OR_HALT(radio.setFrequency(FREQUENCY_MHZ));
  RADIOLIB_OR_HALT(radio.setBandwidth(BANDWIDTH_KHZ));
  RADIOLIB_OR_HALT(radio.setSpreadingFactor(SPREADING));
  RADIOLIB_OR_HALT(radio.setCodingRate(CODING));
  RADIOLIB_OR_HALT(radio.setOutputPower(POWER_DBM));
}
