import json
import re
import shutil
import subprocess
import sys
from pathlib import Path
from urllib.request import urlopen

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from station.__main__ import places, read_line
from station.message import MOVING, SENSOR_ERROR, SIZE, STARTED, Reading, Rejected, decode, encode
from station.report import conclusion, write
from station.review import review, typical_interval
from station.simulate import EVERY, simulate
from station.store import Store
from station.view import start

KEY = bytes(range(16))
KEYS = {1: KEY}


def reading(counter, x=1.25, y=-0.5, battery=4000, flags=0):
    return Reading(1, counter, x, y, battery, flags)


def reason(store, packet, keys=KEYS):
    with pytest.raises(Rejected) as error:
        store.receive(packet, keys, 0)
    return str(error.value)


def rows(values, flags=None, every=10):
    store = Store(":memory:")
    for n, value in enumerate(values):
        if value is not None:
            store.receive(encode(reading(n + 1, value, 0, flags=(flags or {}).get(n, 0)), KEY), KEYS, n * every)
    return store.readings(1)


@pytest.mark.parametrize("x,y,battery,flags", [(0, 0, 0, 0), (-90, 90, 5000, 7), (90, -90, 3712, 1), (0.01, -0.01, 1, 4)])
def test_a_reading_arrives_without_changes(x, y, battery, flags):
    sent = reading(7, x, y, battery, flags)
    packet = encode(sent, KEY)
    assert len(packet) == SIZE == 20 and decode(packet, KEYS) == sent


def test_the_same_reading_looks_different_each_time():
    a, b = encode(reading(1), KEY), encode(reading(2), KEY)
    assert a[5:] != b[5:] and bytes.fromhex("2383") not in a  # 9000 + 125


def test_every_changed_bit_is_rejected():
    packet = encode(reading(9), KEY)
    for bit in range(8 * SIZE):
        changed = bytearray(packet)
        changed[bit // 8] ^= 1 << bit % 8
        with pytest.raises(Rejected):
            decode(bytes(changed), KEYS)


def test_attacks_are_rejected_and_written_down():
    store = Store(":memory:")
    first, second = encode(reading(5), KEY), encode(reading(6), KEY)
    store.receive(first, KEYS, 0)
    store.receive(second, KEYS, 1)
    assert reason(store, second) == "repeated message"
    assert reason(store, first) == "repeated message"
    assert reason(store, encode(reading(7), bytes(16))) == "false seal"
    assert reason(store, encode(Reading(2, 7, 0, 0, 0), KEY)) == "unknown node"
    assert reason(store, b"hello") == "wrong size"
    assert len(store.readings(1)) == 2 and len(store.rejected()) == 5


def test_the_original_message_is_kept_and_can_be_verified_again():
    packet = encode(reading(1), KEY)
    store = Store(":memory:")
    store.receive(packet, KEYS, 0)
    assert store.readings(1)[0]["packet"] == packet


def test_lost_messages_are_counted_but_a_restart_is_not():
    data = rows([0, 0, None, None, 0, 0, None, 0], flags={0: STARTED, 7: STARTED})
    result = review(1, data, 70, 1, 10)
    assert (result.received, result.lost, result.restarts) == (5, 2, 1)


def test_a_restart_is_detected_when_its_first_message_is_lost():
    store = Store(":memory:")
    for counter, flags in ((9, 0), (10, 0), (259, STARTED), (260, STARTED), (262, STARTED), (264, 0)):
        store.receive(encode(reading(counter, flags=flags), KEY), KEYS, counter)
    result = review(1, store.readings(1), 264, 1, 10)
    assert (result.lost, result.restarts) == (2, 1)


def test_the_interval_is_learned_from_the_data():
    assert typical_interval(rows([0, 0, None, 0, 0], every=600)) == 600
    assert typical_interval(rows([0])) is None


def test_reports_without_enough_data(tmp_path):
    for values in ([], [0.0], [0.0] * 6):
        data = rows(values)
        write(tmp_path, [review(1, data, 60, 1, 10)] if data else [], [], 60, 1, 10)


def test_damaged_lines_of_the_usb_are_ignored(capsys):
    packet = encode(reading(1), KEY).hex()
    assert read_line(f"P,{packet},-90,5.5")[1:] == (-90, 5.5)
    for line in ("", "P", f"P,{packet},nan,5", f"P,{packet},inf,5", f"P,{packet[:-1]},-90,5", "P,zz,-90,5", "Heltec started"):
        assert read_line(line) is None
    store = Store(":memory:")
    store.receive(bytes.fromhex(packet), KEYS, 0)  # without strength of the signal
    places(store)
    assert "1" in capsys.readouterr().out


def test_the_live_page_receives_the_data_and_never_the_key(tmp_path):
    path = tmp_path / "station.db"
    store = Store(path)
    for counter in (1, 2, 4):
        store.receive(encode(reading(counter), KEY), KEYS, counter)
    store.db.close()
    server = start(path, port=0)
    try:
        address = f"http://127.0.0.1:{server.server_port}"
        text = urlopen(f"{address}/live?after=1").read().decode()
        page = urlopen(f"{address}/?live").read().decode()
    finally:
        server.shutdown()
    answer = json.loads(text)
    assert [r["counter"] for r in answer["readings"]] == [2, 4] and (answer["accepted"], answer["lost"]) == (3, 1)
    assert answer["readings"][0]["x"] == 1.25 and KEY.hex() not in text and "Tilt Monitor" in page


@pytest.mark.skipif(not shutil.which("node"), reason="needs Node.js")
def test_the_browser_encrypts_like_the_station():
    values = [(1, 0, 0, 0, 0), (258, 1.25, -0.5, 4000, 1), (4294967295, -90, 90, 5000, 7), (70000, 0.07, 0.29, 3712, 2)]
    code = ("const { encode, decode } = require(process.argv[1]); const key = [...Array(16).keys()];"
            "for (const [counter, x, y, battery, flags] of JSON.parse(process.argv[2])) {"
            "const m = encode({ node: 1, counter, x, y, battery, flags }, key), r = decode(m, key); m[8] ^= 1;"
            "console.log(Buffer.from(encode(r, key)).toString('hex'), decode(m, key)); }")
    lines = subprocess.run(["node", "-e", code, str(ROOT / "demo" / "ccm.js"), json.dumps(values)], capture_output=True, text=True, check=True).stdout.split("\n")
    assert lines[:4] == [encode(Reading(1, *value), KEY).hex() + " null" for value in values]


def test_one_high_reading_is_not_an_alert_and_three_are():
    calm = [0.0] * 6
    assert review(1, rows(calm + [3, 0, 3, 3, 0]), 110, 1, 10).alert_since is None
    assert review(1, rows(calm + [3, 3, 3]), 90, 1, 10).alert_since == 80


def test_an_alert_ends_after_three_low_readings_and_not_after_one():
    calm = [0.0] * 6
    assert review(1, rows(calm + [2, 2, 2, 0.9, 2.5, 2.5]), 120, 1, 10).alert_since == 80
    ended = review(1, rows(calm + [2, 2, 2, 0, 0, 0]), 120, 1, 10)
    assert ended.alert_since is None and "ended" in ended.warnings[0]


def test_the_conclusion_never_says_under_the_limit_when_the_last_reading_is_over():
    result = review(1, rows([0.0] * 6 + [2.5, 2.5]), 80, 1, 10)
    assert result.alert_since is None and "not confirmed" in conclusion(result, 1)


def test_doubtful_readings_are_not_used():
    result = review(1, rows([0.0] * 6 + [9, 9, 9], flags={6: MOVING, 7: SENSOR_ERROR, 8: MOVING}), 90, 1, 10)
    assert result.doubtful == 3 and result.alert_since is None and max(change for _, change in result.points) == 0


def test_silence_and_low_battery_give_a_warning():
    store = Store(":memory:")
    store.receive(encode(reading(1, battery=3300), KEY), KEYS, 0)
    assert len(review(1, store.readings(1), 7200, 1, 10).warnings) == 2
    assert review(1, rows([0.0] * 6), 60, 1, 10).warnings == []
    store = Store(":memory:")
    store.receive(encode(reading(1, battery=120), KEY), KEYS, 0)  # powered by USB, without battery
    assert review(1, store.readings(1), 5, 1, 10).warnings == []


def test_the_simulation_finds_the_movement_and_the_three_attacks(tmp_path):
    store = Store(":memory:")
    now = simulate(store, KEY, 1_000_000)
    result = review(1, store.readings(1), now, 1.0, EVERY)
    assert 5 < (result.alert_since - 1_000_000) / 86400 < 7
    assert sorted(row["reason"] for row in store.rejected()) == ["false seal", "false seal", "repeated message"]
    page = write(tmp_path, [result], store.rejected(), now, 1.0, EVERY, simulated=True).read_text(encoding="utf-8")
    assert "SIMULATED DATA" in page and conclusion(result, 1.0) in page


def test_the_board_repeats_the_message_of_the_station():
    text = (ROOT / "firmware" / "node" / "seal.h").read_text(encoding="utf-8")
    message = bytes(int(v, 16) for v in re.search(r"TEST_MESSAGE\[20\] = \{(.*?)\}", text).group(1).split(","))
    payload = bytes(int(v, 16) for v in re.search(r"TEST_PAYLOAD\[7\] = \{(.*?)\}", text).group(1).split(","))
    sent = reading(258, 1.25, -0.5, 4000, STARTED)
    assert message == encode(sent, KEY) and decode(message, KEYS) == sent
    assert payload == b"".join(v.to_bytes(2, "big") for v in (9125, 8950, 4000)) + bytes([STARTED])


def test_the_two_boards_use_the_same_radio_settings():
    a, b = (ROOT / "firmware" / name / "radio_settings.h" for name in ("node", "base"))
    assert a.read_text(encoding="utf-8") == b.read_text(encoding="utf-8")
