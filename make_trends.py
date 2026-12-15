"""Aggregate garment tags into trending categories/colors/materials.

Each entry in garments.json is one identified garment from one post:
{date, brand, item, category, color, material, likes, url}
Trending = how often a tag appears + how well those posts performed.
"""
import json, os, statistics
from collections import defaultdict
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

BASE = os.path.expanduser("~/workspace/brand-instagram-report")
with open(f"{BASE}/garments.json") as f:
    data = json.load(f)
entries = data["entries"]

def aggregate(key):
    groups = defaultdict(list)
    for e in entries:
        if e[key] in ("to tag", "tagged outfit", "scene", "outfit board", "unknown", "multi"):
            continue
        groups[e[key]].append(e)
    rows = []
    for name, items in groups.items():
        likes = [i["likes"] for i in items]
        rows.append({
            "name": name, "count": len(items),
            "avg_likes": round(statistics.mean(likes)),
            "total_likes": sum(likes),
            "brands": sorted({i["brand"] for i in items}),
            "latest": max(i["date"] for i in items),
        })
    return sorted(rows, key=lambda r: (r["count"], r["avg_likes"]), reverse=True)

trends = {k: aggregate(k) for k in ("category", "color", "material")}
print(json.dumps(trends, indent=2))
with open(f"{BASE}/trends.json", "w") as f:
    json.dump(trends, f, indent=2)

plt.rcParams.update({"font.family": "DejaVu Sans", "axes.edgecolor": "#d8cbb2",
                     "axes.labelcolor": "#3e2a18", "xtick.color": "#8a755a",
                     "ytick.color": "#3e2a18", "text.color": "#3e2a18"})
fig, axes = plt.subplots(1, 3, figsize=(16, 6))
fig.patch.set_facecolor("#f7f2e7")
for ax, (key, title, color) in zip(axes, [
    ("category", "Trending garments", "#b06a2c"),
    ("color", "Trending colors / patterns", "#a0522d"),
    ("material", "Trending materials", "#7d8c5c"),
]):
    rows = trends[key][:7][::-1]
    ax.set_facecolor("#fffdf7")
    for s in ax.spines.values():
        s.set_color("#d8cbb2")
    ax.grid(axis="x", color="#d8cbb2", alpha=.5)
    ax.barh([r["name"] for r in rows], [r["avg_likes"] for r in rows], color=color)
    for i, r in enumerate(rows):
        ax.text(r["avg_likes"] + 60, i, f'{r["avg_likes"]:,} avg · {r["count"]}x',
                va="center", fontsize=11)
    ax.set_title(title, fontsize=15, loc="left")
    ax.set_xlabel("Average likes per post")
    ax.set_xlim(0, max(r["avg_likes"] for r in rows) * 1.45)
fig.suptitle("What's trending — garments identified in posts, rolling collected posts",
             fontsize=19, x=.04, ha="left")
fig.text(.04, .02, f"Based on {len(entries)} tagged garments from collected posts. Bar = average likes; label shows post count.",
         fontsize=12, color="#8a755a")
plt.tight_layout(rect=[0, .06, 1, .92])
out = f"{BASE}/static/assets/garment-trends.png"
fig.savefig(out, dpi=130, facecolor=fig.get_facecolor())
print("saved", out)
