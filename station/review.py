"""Review the data automatically: what is missing, what is not reliable and what has moved."""
from dataclasses import dataclass, field
from datetime import datetime
from math import hypot
from statistics import median

from .message import MOVING, SENSOR_ERROR, STARTED

ZERO_READINGS = 6      # the first good readings define the zero
IN_A_ROW = 3           # one high reading is not an alert, and one low reading does not end it
RECENT = 6             # the node marks this number of messages after each start
LOW_BATTERY_MV = 3500
NO_BATTERY_MV = 1000   # powered by USB


@dataclass
class Review:
    node: int
    points: list = field(default_factory=list)  # (time, change in degrees) of the good readings
    received: int = 0
    lost: int = 0
    doubtful: int = 0
    restarts: int = 0
    alert_since: float | None = None
    warnings: list = field(default_factory=list)


def restarted(before, after):
    """The node marks its first messages, so a restart is seen even if the first one is lost."""
    return bool(after["flags"] & STARTED) and (not before["flags"] & STARTED or after["counter"] - before["counter"] > RECENT)


def lost_between(before, after):
    """In a restart the counter jumps, so the messages lost there cannot be counted."""
    return 0 if restarted(before, after) else after["counter"] - before["counter"] - 1


def typical_interval(rows):
    """Seconds between messages, learned from the data."""
    return median(b["received"] - a["received"] for a, b in zip(rows, rows[1:])) if len(rows) > 1 else None


def review(node, rows, now, limit, every):
    """`limit` in degrees, `every` in seconds between messages."""
    result = Review(node, received=len(rows))
    result.lost = sum(lost_between(a, b) for a, b in zip(rows, rows[1:]))
    result.restarts = sum(restarted(a, b) for a, b in zip(rows, rows[1:]))
    good = [row for row in rows if not row["flags"] & (MOVING | SENSOR_ERROR)]
    result.doubtful = len(rows) - len(good)
    if len(good) >= ZERO_READINGS:
        zero_x, zero_y = (median(row[name] for row in good[:ZERO_READINGS]) for name in ("tilt_x", "tilt_y"))
        result.points = [(row["received"], hypot(row["tilt_x"] - zero_x, row["tilt_y"] - zero_y)) for row in good]
    high = low = 0
    ended = None
    for time, change in result.points:
        high, low = (high + 1, 0) if change > limit else (0, low + 1)
        if high >= IN_A_ROW and result.alert_since is None:
            result.alert_since, ended = time, None
        elif low >= IN_A_ROW and result.alert_since is not None:
            result.alert_since, ended = None, time
    if ended is not None:
        result.warnings.append(f"an alert ended at {datetime.fromtimestamp(ended):%Y-%m-%d %H:%M}")
    if rows and now - rows[-1]["received"] > 3 * every:
        result.warnings.append(f"no messages for {(now - rows[-1]['received']) / 3600:.1f} hours")
    if rows and NO_BATTERY_MV < rows[-1]["battery_mv"] < LOW_BATTERY_MV:
        result.warnings.append(f"low battery: {rows[-1]['battery_mv'] / 1000:.2f} V")
    if rows and rows[-1]["flags"] & SENSOR_ERROR:
        result.warnings.append("the sensor does not answer")
    return result
