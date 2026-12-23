"""The message of 20 bytes that travels by radio.

    byte 0       node                      visible, but protected against changes
    bytes 1-4    counter                   visible, but protected against changes
    bytes 5-11   tilts, battery and flags  encrypted
    bytes 12-19  seal                      changes if any other byte changes

The method is AES-CCM with a key of 128 bits, the same family that Bluetooth uses for small messages.
"""
from dataclasses import dataclass

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESCCM

HEADER, PAYLOAD, SEAL = 5, 7, 8
SIZE = HEADER + PAYLOAD + SEAL
STARTED, MOVING, SENSOR_ERROR = 1, 2, 4  # flags


class Rejected(Exception):
    """The message is not accepted. The text says why."""


@dataclass(frozen=True)
class Reading:
    node: int
    counter: int
    tilt_x: float  # degrees
    tilt_y: float
    battery_mv: int
    flags: int = 0


def nonce(header):
    """A number that is never repeated with the same key, because the counter only increases."""
    return header + bytes(8)


def encode(reading, key):
    header = bytes([reading.node]) + reading.counter.to_bytes(4, "big")
    x, y = (round(value * 100) + 9000 for value in (reading.tilt_x, reading.tilt_y))
    payload = b"".join(value.to_bytes(2, "big") for value in (x, y, reading.battery_mv)) + bytes([reading.flags])
    return header + AESCCM(key, tag_length=SEAL).encrypt(nonce(header), payload, header)


def decode(packet, keys):
    """Return the reading, or raise Rejected. `keys` has one key for each node."""
    if len(packet) != SIZE:
        raise Rejected("wrong size")
    header = packet[:HEADER]
    if header[0] not in keys:
        raise Rejected("unknown node")
    try:
        data = AESCCM(keys[header[0]], tag_length=SEAL).decrypt(nonce(header), packet[HEADER:], header)
    except InvalidTag:
        raise Rejected("false seal") from None
    x, y, battery = (int.from_bytes(data[i:i + 2], "big") for i in (0, 2, 4))
    return Reading(header[0], int.from_bytes(header[1:], "big"), (x - 9000) / 100, (y - 9000) / 100, battery, data[6])
