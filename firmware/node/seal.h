// Encrypt and seal a message with AES-CCM. station/message.py describes the 20 bytes and opens them.
#pragma once
#include <psa/crypto.h>
#include <string.h>

static psa_key_id_t open_key(const uint8_t *key) {
  psa_key_attributes_t about = PSA_KEY_ATTRIBUTES_INIT;
  psa_set_key_usage_flags(&about, PSA_KEY_USAGE_ENCRYPT);
  psa_set_key_algorithm(&about, PSA_ALG_AEAD_WITH_SHORTENED_TAG(PSA_ALG_CCM, 8));
  psa_set_key_type(&about, PSA_KEY_TYPE_AES);
  psa_set_key_bits(&about, 128);
  psa_key_id_t id = 0;
  if (psa_crypto_init() != PSA_SUCCESS || psa_import_key(&about, key, 16, &id) != PSA_SUCCESS) return 0;
  return id;
}

static bool seal(psa_key_id_t key, uint8_t node, uint32_t counter, const uint8_t *payload, uint8_t *message) {
  message[0] = node;
  for (int i = 0; i < 4; i++) message[1 + i] = counter >> (24 - 8 * i);
  uint8_t nonce[13] = {0};  // never repeated with the same key, because the counter only increases
  memcpy(nonce, message, 5);
  size_t size = 0;
  return psa_aead_encrypt(key, PSA_ALG_AEAD_WITH_SHORTENED_TAG(PSA_ALG_CCM, 8), nonce, sizeof(nonce),
                          message, 5, payload, 7, message + 5, 15, &size) == PSA_SUCCESS && size == 15;
}

// A message calculated by station/message.py with a public test key. The board must obtain the same one.
static const uint8_t TEST_KEY[16] = {0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15};
static const uint8_t TEST_PAYLOAD[7] = {0x23, 0xa5, 0x22, 0xf6, 0x0f, 0xa0, 0x01};
static const uint8_t TEST_MESSAGE[20] = {0x01, 0x00, 0x00, 0x01, 0x02, 0xc7, 0x89, 0x1c, 0x92, 0x6c, 0x44, 0x84, 0xd0, 0x8f, 0x63, 0x7f, 0x5e, 0xa7, 0x8c, 0x0e};

static bool seal_works() {
  uint8_t message[20];
  psa_key_id_t key = open_key(TEST_KEY);
  bool same = key && seal(key, 1, 258, TEST_PAYLOAD, message) && memcmp(message, TEST_MESSAGE, 20) == 0;
  if (key) psa_destroy_key(key);
  return same;
}
