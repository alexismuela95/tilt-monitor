"""Show the page of the demo with the real data. It only answers to this computer, and it never sends the key."""
import json
import threading
import time
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from .message import MOVING, SENSOR_ERROR
from .review import lost_between, restarted, typical_interval
from .store import Store

DEMO = Path(__file__).resolve().parents[1] / "demo"


def live(store, after, now):
    """The readings after a counter, and the state of the station. The page shows the first node."""
    nodes = store.nodes()
    rows = store.readings(nodes[0]) if nodes else []
    rejected = store.rejected()
    every = typical_interval(rows) or 10
    pairs = list(zip([None, *rows], rows))
    if after < 0:
        pairs = pairs[-60:]
    recent = rejected and now - rejected[-1]["received"] < every
    return {
        "readings": [{
            "counter": row["counter"], "x": row["tilt_x"], "y": row["tilt_y"], "battery": row["battery_mv"], "rssi": row["rssi"],
            "good": not row["flags"] & (MOVING | SENSOR_ERROR), "failed": bool(row["flags"] & SENSOR_ERROR), "restarted": before is not None and restarted(before, row),
            "packet": row["packet"].hex()} for before, row in pairs if row["counter"] > after],
        "accepted": len(rows), "rejected": len(rejected), "lost": sum(lost_between(a, b) for a, b in zip(rows, rows[1:])),
        "reason": rejected[-1]["reason"] if recent else "", "every": every, "age": now - rows[-1]["received"] if rows else 0}


class Page(SimpleHTTPRequestHandler):
    def __init__(self, *args, database, **options):
        self.database = database
        super().__init__(*args, directory=str(DEMO), **options)

    def do_GET(self):
        address = urlparse(self.path)
        if address.path != "/live":
            return super().do_GET()
        try:
            after = int(parse_qs(address.query).get("after", ["-1"])[0])
        except ValueError:
            return self.send_error(400)
        store = Store(self.database)
        try:
            body = json.dumps(live(store, after, time.time())).encode()
        finally:
            store.db.close()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *_):
        pass


def start(database, port=8000):
    server = ThreadingHTTPServer(("127.0.0.1", port), partial(Page, database=database))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server
