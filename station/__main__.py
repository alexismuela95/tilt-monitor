"""The station of the tilt sensors.

    python -m station key                      create the key of the node (only once)
    python -m station listen --port COM3       receive, verify, store and report
    python -m station listen --port COM3 --view   the same, and show it live in the browser
    python -m station simulate                 try everything with invented data, without boards
    python -m station report                   write the report again
    python -m station places                   compare the tests, by the name given in --place
"""
import argparse
import secrets
import sys
import time
from math import isfinite
from pathlib import Path
from statistics import mean, pstdev

from . import report as pages
from .message import Rejected
from .review import lost_between, review, typical_interval
from .simulate import simulate
from .store import Store
from .view import start

ROOT = Path(__file__).resolve().parents[1]
KEY, KEY_HEADER = ROOT / "station.key", ROOT / "firmware" / "node" / "key.h"


def create_key():
    if KEY.exists() or KEY_HEADER.exists():
        raise SystemExit("There is already a key. A new one needs the node to be loaded again: delete station.key and key.h first.")
    key = secrets.token_bytes(16)
    KEY.write_text(key.hex() + "\n", encoding="ascii")
    values = ", ".join(f"0x{byte:02x}" for byte in key)
    KEY_HEADER.write_text(f"// Secret. Git ignores this file.\n#pragma once\nstatic const uint8_t KEY[16] = {{{values}}};\n", encoding="ascii")
    print("Key created in station.key and firmware/node/key.h. Do not publish them.")


def load_keys():
    if not KEY.exists():
        raise SystemExit("There is no key. Create it with: python -m station key")
    return {1: bytes.fromhex(KEY.read_text(encoding="ascii"))}


def read_line(line):
    """Return (message, strength, quality) of a line of the base, or None if it is damaged."""
    fields = line.strip().split(",")
    try:
        packet, rssi, snr = bytes.fromhex(fields[1]), float(fields[2]), float(fields[3])
    except (ValueError, IndexError):
        return None
    return (packet, rssi, snr) if fields[0] == "P" and isfinite(rssi) and isfinite(snr) else None


def make_report(store, args, now, simulated=False):
    every = args.every or max([typical_interval(store.readings(node)) or 0 for node in store.nodes()], default=0) or 600
    reviews = [review(node, store.readings(node), now, args.limit, every) for node in store.nodes()]
    path = pages.write(args.out, reviews, store.rejected(), now, args.limit, every, simulated)
    for item in reviews:
        print(pages.conclusion(item, args.limit) + "".join(f". Warning: {text}" for text in item.warnings))
    print(f"Report: {path}")


def listen(store, args):
    import serial

    keys, next_report = load_keys(), time.time() + args.report_every
    with serial.Serial(args.port, 115200, timeout=1) as board:
        print("Listening. Ctrl+C to finish.")
        if args.view:
            start(args.db)
            print("Open http://localhost:8000/?live")
        while True:
            message = read_line(board.readline().decode("ascii", errors="ignore"))
            if message:
                packet, rssi, snr = message
                try:
                    r = store.receive(packet, keys, time.time(), rssi, snr, args.place)
                    print(f"{r.counter:6d}  x {r.tilt_x:7.2f}°  y {r.tilt_y:7.2f}°  {r.battery_mv} mV  {rssi:.0f} dBm")
                except Rejected as reason:
                    print(f"REJECTED: {reason}")
            if time.time() >= next_report:
                next_report += args.report_every
                make_report(store, args, time.time())


def places(store):
    print(f"{'place':16}{'received':>9}{'lost':>6}{'signal':>8}{'tilt x':>9}{'tilt y':>9}{'spread':>8}")
    for node in store.nodes():
        rows = store.readings(node)
        for place in dict.fromkeys(row["place"] for row in rows):
            lost = sum(lost_between(a, b) for a, b in zip(rows, rows[1:]) if a["place"] == b["place"] == place)
            here = [row for row in rows if row["place"] == place]
            x, y = ([row[name] for row in here] for name in ("tilt_x", "tilt_y"))
            signals = [row["rssi"] for row in here if row["rssi"] is not None]
            signal = f"{mean(signals):.0f}" if signals else "-"
            print(f"{place[:15]:16}{len(here):9}{lost:6}{signal:>8}{mean(x):9.2f}{mean(y):9.2f}{max(pstdev(x), pstdev(y)):8.3f}")


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("command", choices=("key", "listen", "simulate", "report", "places"))
    parser.add_argument("--port")
    parser.add_argument("--place", default="", help="name of the test, for example 50m")
    parser.add_argument("--view", action="store_true", help="show the data live at http://localhost:8000/?live")
    parser.add_argument("--db", default="station.db")
    parser.add_argument("--out", default="report")
    parser.add_argument("--limit", type=float, default=1.0, help="degrees of change that produce an alert")
    parser.add_argument("--every", type=float, help="seconds between messages. If it is not given, it is learned from the data")
    parser.add_argument("--report-every", type=float, default=3600, help="seconds between reports")
    args = parser.parse_args()
    if args.command == "key":
        create_key()
    elif args.command == "simulate":
        store = Store(":memory:")
        now = simulate(store, secrets.token_bytes(16), time.time() - 7 * 86400)
        make_report(store, args, now, simulated=True)
    elif args.command == "listen":
        if not args.port:
            parser.error("listen needs --port")
        try:
            listen(Store(args.db), args)
        except KeyboardInterrupt:
            print("Finished.")
    elif not Path(args.db).exists():
        raise SystemExit(f"There is no data in {args.db}")
    elif args.command == "report":
        make_report(Store(args.db), args, time.time())
    else:
        places(Store(args.db))


if __name__ == "__main__":
    main()
