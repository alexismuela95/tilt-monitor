"""Write the report: one figure and one page that opens in any browser."""
import base64
import html
from datetime import datetime
from pathlib import Path

INK, GREY, PALE, BLUE, RED = "#262626", "#737373", "#D9D9D9", "#174A7E", "#B3402A"


def moment(time):
    return datetime.fromtimestamp(time).strftime("%Y-%m-%d %H:%M")


def conclusion(review, limit):
    if review.alert_since is not None:
        return f"Node {review.node} has been over {limit:g}° since {moment(review.alert_since)}"
    if not review.points:
        return f"Node {review.node} does not have enough good readings yet"
    if review.points[-1][1] > limit:
        return f"The last reading of node {review.node} is over {limit:g}°, not confirmed yet"
    return f"Node {review.node} is under the limit: the last change is {review.points[-1][1]:.2f}°"


def figure(review, limit, every, path, simulated=False):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.dates as dates
    import matplotlib.pyplot as plt
    plt.rcParams["font.family"] = ["Century Gothic", "DejaVu Sans"]
    fig = plt.figure(figsize=(11, 4.6))
    ax = fig.add_axes((0.07, 0.12, 0.8, 0.62))
    times, changes = [], []
    for time, change in review.points:
        if times and time - last > 2.5 * every:  # a hole in the data is drawn as a hole
            times.append(datetime.fromtimestamp((time + last) / 2))
            changes.append(float("nan"))
        times.append(datetime.fromtimestamp(time))
        changes.append(change)
        last = time
    alert = review.alert_since is not None
    ax.plot(times, changes, color=BLUE, lw=1.4, marker="o", markersize=1.6)  # the marker shows isolated readings
    ax.axhline(limit, color=RED, lw=1)
    ax.text(1.01, limit, f"Limit {limit:g}°", color=RED, fontsize=11, va="center", transform=ax.get_yaxis_transform())
    if not times:
        ax.set_xticks([])
    else:
        ax.text(1.01, changes[-1], f"{changes[-1]:.2f}°", color=RED if alert else BLUE, fontsize=15, weight="bold", va="center", transform=ax.get_yaxis_transform())
    ax.set_ylim(0, max([limit * 1.3, *(change for _, change in review.points)]) * 1.08)
    ax.set_ylabel("Change of tilt, in degrees", color=GREY, fontsize=11)
    if times:
        ax.xaxis.set_major_formatter(dates.ConciseDateFormatter(ax.xaxis.get_major_locator()))
    ax.spines[["top", "right"]].set_visible(False)
    ax.spines[["left", "bottom"]].set_color(PALE)
    ax.tick_params(colors=GREY, labelsize=10, length=0)
    fig.text(0.03, 0.92, conclusion(review, limit), fontsize=16, weight="bold", color=INK, va="center")
    fig.text(0.03, 0.84, ("SIMULATED DATA. " if simulated else "") + "Change from the first readings. The empty spaces are lost messages or doubtful readings.",
             fontsize=11, color=GREY, va="center")
    fig.savefig(path, dpi=160, facecolor="white")
    plt.close(fig)


def write(folder, reviews, rejected, now, limit, every, simulated=False):
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    parts = []
    for item in reviews:
        image = folder / f"node-{item.node}.png"
        figure(item, limit, every, image, simulated)
        total = item.received + item.lost
        rows = (("Messages received", f"{item.received:,} of {total:,} ({item.received / total:.1%})" if total else "0"),
                ("Lost messages", f"{item.lost}"), ("Doubtful readings, not used", f"{item.doubtful}"),
                ("Restarts of the node", f"{item.restarts}"), ("Warnings", "; ".join(item.warnings) or "none"))
        table = "".join(f"<tr><td>{a}</td><td>{html.escape(b)}</td></tr>" for a, b in rows)
        picture = base64.b64encode(image.read_bytes()).decode()
        parts.append(f'<img alt="{html.escape(conclusion(item, limit))}" src="data:image/png;base64,{picture}"><table>{table}</table>')
    reasons = {}
    for row in rejected:
        reasons[row["reason"]] = reasons.get(row["reason"], 0) + 1
    listed = "".join(f"<tr><td>{html.escape(reason)}</td><td>{count}</td></tr>" for reason, count in reasons.items()) or "<tr><td>none</td><td></td></tr>"
    page = f"""<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width">
<title>Tilt report</title><style>body{{font:16px/1.5 "Century Gothic",Arial,sans-serif;color:{INK};background:#fff;max-width:900px;margin:32px auto;padding:0 16px}}
img{{max-width:100%}}table{{border-collapse:collapse;margin:8px 0 32px}}td{{border-bottom:1px solid {PALE};padding:6px 24px 6px 0}}p,h2{{color:{GREY};font-weight:400}}h2{{font-size:18px}}</style>
<p>Tilt report, {moment(now)}{" · SIMULATED DATA" if simulated else ""}</p>{"".join(parts)}<h2>Rejected messages</h2><table>{listed}</table></html>
"""
    (folder / "index.html").write_text(page, encoding="utf-8")
    return folder / "index.html"
