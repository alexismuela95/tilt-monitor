"""Draw the figures of the README. Usage: python images/make_figures.py"""
import csv
from math import hypot
from pathlib import Path
from statistics import median

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

HERE = Path(__file__).parent
INK, GREY, PALE, BLUE = "#262626", "#737373", "#D9D9D9", "#174A7E"
RED = "#B3402A"
plt.rcParams["font.family"] = ["Century Gothic", "DejaVu Sans"]


def canvas(width, height, title, text):
    """The coordinates are pixels, from the top left corner."""
    fig = plt.figure(figsize=(width / 100, height / 100))
    ax = fig.add_axes((0, 0, 1, 1))
    ax.set(xlim=(0, width), ylim=(height, 0))
    ax.axis("off")
    ax.text(30, 36, title, fontsize=17, weight="bold", color=INK, va="center")
    ax.text(30, 68, text, fontsize=12, color=GREY, va="center")
    return fig, ax


def save(fig, name):
    fig.savefig(HERE / f"{name}.png", dpi=180, facecolor="white")
    plt.close(fig)


def path():
    fig, ax = canvas(1100, 370, "From the sensor to the report, without copying data by hand",
                     "The measurement is encrypted before it leaves the node and is only opened in the station.")
    ax.add_patch(plt.Rectangle((262, 128), 556, 112, color="#EAF0F6", lw=0))
    ax.text(540, 262, "Encrypted all the way", fontsize=12, weight="bold", color=BLUE, ha="center", va="center")
    blocks = ((30, "Node", ("Measures the tilt", "Encrypts it")), (300, "Radio", ("20 bytes", "LoRa, 915 MHz")),
              (570, "Base", ("Passes the message", "Does not have the key")), (840, "Station", ("Verifies and stores", "Reviews and reports")))
    for n, (x, name, lines) in enumerate(blocks):
        ends = n in (0, 3)
        ax.add_patch(plt.Rectangle((x, 142), 230, 84, facecolor=BLUE if ends else "white", edgecolor=BLUE, lw=1.4, zorder=2))
        ax.text(x + 16, 162, name, fontsize=14, weight="bold", color="white" if ends else BLUE, va="center", zorder=3)
        for i, line in enumerate(lines):
            ax.text(x + 16, 185 + 21 * i, line, fontsize=11.5, color="white" if ends else INK, va="center", zorder=3)
        if n < 3:
            ax.annotate("", (x + 268, 184), (x + 232, 184), arrowprops={"arrowstyle": "-|>", "color": BLUE, "lw": 1.6}, zorder=4)
    ax.text(30, 320, "The station rejects a message that was changed, repeated or sent by another device, and writes down the reason.",
            fontsize=12, color=INK, va="center")
    save(fig, "path")


def air(size, spreading=9, bandwidth=125, coding=3, preamble=8):
    """Milliseconds in the air, with the formula of the LoRa datasheet."""
    symbol = 2 ** spreading / bandwidth
    blocks = -(-(8 * size - 4 * spreading + 28 + 16) // (4 * spreading))
    return (preamble + 4.25 + 8 + max(blocks * (coding + 4), 0)) * symbol


def message():
    before, after = air(31), air(20)
    fig, ax = canvas(1100, 350, "The encrypted message is shorter than the original text",
                     "The first version sent text without protection. The new one is encrypted and has a seal of 8 bytes.")
    side = 27
    parts = ((5, "Node, counter", "Visible", "white", BLUE), (7, "Measurement", "Encrypted", BLUE, BLUE), (8, "Seal", "Detects any change", "#A9BDD2", "#A9BDD2"))
    ax.text(30, 128, "Before", fontsize=13, weight="bold", color=GREY, va="center")
    ax.text(30, 149, "31 bytes", fontsize=11, color=GREY, va="center")
    for i, letter in enumerate("I1,1234,-12.34,-12.34,12.34,5,1"):
        ax.add_patch(plt.Rectangle((130 + i * side, 124), side - 3, side, facecolor="white", edgecolor=PALE, lw=1.1))
        ax.text(130 + i * side + 12, 138, letter, fontsize=11, color=GREY, ha="center", va="center")
    ax.text(985, 137, f"{before:.0f} ms", fontsize=16, weight="bold", color=GREY, va="center")
    ax.text(30, 218, "Now", fontsize=13, weight="bold", color=BLUE, va="center")
    ax.text(30, 239, "20 bytes", fontsize=11, color=GREY, va="center")
    x = 130
    for count, name, detail, face, edge in parts:
        for i in range(count):
            ax.add_patch(plt.Rectangle((x + i * side, 214), side - 3, side, facecolor=face, edgecolor=edge, lw=1.1))
        ax.text(x, 262, name, fontsize=11.5, weight="bold", color=INK, va="center")
        ax.text(x, 282, detail, fontsize=11, color=GREY, va="center")
        x += count * side
    ax.text(985, 227, f"{after:.0f} ms", fontsize=16, weight="bold", color=BLUE, va="center")
    ax.text(30, 325, "Time in the air calculated with the LoRa formula: spreading factor 9, 125 kHz, coding 4/7.", fontsize=11, color=GREY, va="center")
    save(fig, "message")


def desk_test():
    """The real test with the two boards. The change is calculated like in station/review.py."""
    rows = [{k: float(v) for k, v in row.items()} for row in csv.DictReader(open(HERE.parent / "docs" / "desk-test.csv", encoding="utf-8"))]
    good = [r for r in rows if int(r["flags"]) & 6 == 0]
    zero = [median(r[k] for r in good[:6]) for k in ("tilt_x", "tilt_y")]
    points = [(r["seconds"] / 60, hypot(r["tilt_x"] - zero[0], r["tilt_y"] - zero[1])) for r in good]
    failed = [r["seconds"] / 60 for r in rows if int(r["flags"]) & 4]
    high = [t for t, change in points if change > 5]
    fig, ax = canvas(1100, 430, "The system saw the movement, and it also saw its own failure",
                     f"Test with the two boards on a desk: {len(rows)} encrypted messages, one every 10 seconds. All of them were verified.")
    end = failed[-1]
    X, Y = lambda t: 80 + 980 * t / end, lambda v: 350 - 3.1 * v
    for v in (0, 20, 40, 60):
        ax.text(68, Y(v), f"{v}°", fontsize=11, color=GREY, ha="right", va="center")
    ax.plot((80, 1060), (Y(0), Y(0)), color=PALE, lw=1)
    ax.plot((80, X(failed[0])), (Y(5), Y(5)), color=RED, lw=1.2)
    ax.text(80, Y(5) - 13, "Limit, 5°", fontsize=11, color=RED, va="center")
    ax.plot([X(t) for t, _ in points], [Y(v) for _, v in points], color=BLUE, lw=1.6)
    ax.scatter([X(t) for t, _ in points], [Y(v) for _, v in points], s=13, color=[RED if v > 5 else BLUE for _, v in points], zorder=3)
    ax.scatter([X(t) for t in failed], [Y(0)] * len(failed), s=20, marker="x", color=GREY, lw=1.1)
    still = max(v for t, v in points if t < high[0])
    ax.text(X(3.2), 262, "Still", fontsize=13, weight="bold", color=BLUE, va="center")
    ax.text(X(3.2), 285, f"The readings change less than {still + .05:.1f}°", fontsize=11.5, color=INK, va="center")
    ax.text(X(high[0]) - 14, 128, "I tilted the sensor", fontsize=13, weight="bold", color=RED, va="center", ha="right")
    ax.text(X(high[0]) - 14, 151, "Three high readings: alert", fontsize=11.5, color=INK, va="center", ha="right")
    ax.text(X(failed[0]) + 14, 262, "A cable came loose", fontsize=13, weight="bold", color=INK, va="center")
    ax.text(X(failed[0]) + 14, 285, "The board reports the failure,", fontsize=11.5, color=INK, va="center")
    ax.text(X(failed[0]) + 14, 306, "and no angle is used", fontsize=11.5, color=INK, va="center")
    for t in range(0, int(end) + 1, 3):
        ax.text(X(t), 374, f"{t} min" if t else "0", fontsize=11, color=GREY, ha="center", va="center")
    save(fig, "desk-test")


if __name__ == "__main__":
    path()
    message()
    desk_test()
