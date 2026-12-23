"""Store the messages in SQLite. The original message is kept, and nothing is changed or deleted."""
import sqlite3

from .message import Rejected, decode

TABLES = """
CREATE TABLE IF NOT EXISTS readings (
    node INTEGER, counter INTEGER, received REAL, tilt_x REAL, tilt_y REAL, battery_mv INTEGER, flags INTEGER,
    rssi REAL, snr REAL, place TEXT, packet BLOB, PRIMARY KEY (node, counter));
CREATE TABLE IF NOT EXISTS rejected (received REAL, reason TEXT, rssi REAL, snr REAL, packet BLOB);
"""


class Store:
    def __init__(self, path):
        self.db = sqlite3.connect(path)
        self.db.row_factory = sqlite3.Row
        self.db.executescript(TABLES)

    def receive(self, packet, keys, received, rssi=None, snr=None, place=""):
        """Verify and store a message. Return the reading, or raise Rejected after writing the reason."""
        try:
            reading = decode(packet, keys)
            last = self.db.execute("SELECT max(counter) FROM readings WHERE node = ?", (reading.node,)).fetchone()[0]
            if last is not None and reading.counter <= last:
                raise Rejected("repeated message")
        except Rejected as reason:
            with self.db:
                self.db.execute("INSERT INTO rejected VALUES (?, ?, ?, ?, ?)", (received, str(reason), rssi, snr, packet))
            raise
        with self.db:
            self.db.execute("INSERT INTO readings VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)", (
                reading.node, reading.counter, received, reading.tilt_x, reading.tilt_y, reading.battery_mv, reading.flags,
                rssi, snr, place, packet))
        return reading

    def nodes(self):
        return [row[0] for row in self.db.execute("SELECT DISTINCT node FROM readings ORDER BY node")]

    def readings(self, node):
        return self.db.execute("SELECT * FROM readings WHERE node = ? ORDER BY counter", (node,)).fetchall()

    def rejected(self):
        return self.db.execute("SELECT * FROM rejected ORDER BY received").fetchall()
