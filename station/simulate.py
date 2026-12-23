"""Seven days of INVENTED data, to try the station without the boards."""
import random
from math import pi, sin

from .message import MOVING, STARTED, Reading, Rejected, encode

EVERY = 600
MESSAGES = 7 * 24 * 6


def simulate(store, key, start, seed=1):
    """One node that starts to move on the fifth day, with lost messages and three attacks."""
    chance = random.Random(seed)
    packets = []
    for n in range(MESSAGES):
        day = n * EVERY / 86400
        daily = 0.05 * sin(2 * pi * day)  # the temperature also moves the reading
        movement = max(0, day - 4.5) * 0.6
        touched = 300 <= n < 303
        reading = Reading(1, n + 1, 1.2 + daily + movement + chance.gauss(0, 0.03), -0.4 + movement / 3 + chance.gauss(0, 0.03),
                          round(4150 - 60 * day), (STARTED if n < 6 else 0) | (MOVING if touched else 0))
        packets.append(encode(reading, key))
        if chance.random() < 0.03 or 500 <= n < 512:
            continue
        store.receive(packets[-1], {1: key}, start + n * EVERY, -95 + chance.gauss(0, 4), 5 + chance.gauss(0, 2), "simulated")
    changed = bytearray(packets[-1])
    changed[6] ^= 1
    invented = encode(Reading(1, MESSAGES + 5, 0, 0, 4000), bytes(16))
    for packet in (packets[400], bytes(changed), invented):
        try:
            store.receive(packet, {1: key}, start + MESSAGES * EVERY, -80, 8, "simulated")
        except Rejected:
            pass
    return start + (MESSAGES - 1) * EVERY
