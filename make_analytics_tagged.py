"""Analytics across ALL tracked brands from tagged posts in garments.json."""
import base64, json, os, statistics
from collections import defaultdict
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

BASE = os.path.expanduser("~/workspace/brand-instagram-report")
entries = [e for e in json.load(open(f"{BASE}/garments.json"))["entries"]
           if e.get("tagged")]
by_brand = defaultdict(list)
for e in entries:
    by_brand[e["brand"]].append(e)

summary, by_date = [], {}
for brand, items in by_brand.items():
    likes = [i["likes"] for i in items]
    summary.append({
        "brand": brand, "posts_collected": len(items),
        "total_likes": sum(likes), "avg_likes": round(statistics.mean(likes)),
        "median_likes": round(statistics.median(likes)),
        "top_likes": max(likes),
        "avg_comments": round(statistics.mean(
            [i.get("comments", 0) for i in items]), 1),
    })
    days = defaultdict(int)
    for i in items:
        days[i["date"]] += i["likes"]
    by_date[brand] = sorted(days.items())
summary.sort(key=lambda r: r["avg_likes"], reverse=True)
dates = [e["date"] for e in entries]
analytics = {
    "window": f"{min(dates)} to {max(dates)} · tagged posts, all brands",
    "summary": summary, "by_date": by_date,
    "total_tagged_posts": len(entries),
}
json.dump(analytics, open(f"{BASE}/analytics.json", "w"), indent=2)
print(json.dumps(summary, indent=2))

plt.rcParams.update({"font.family": "DejaVu Sans", "axes.edgecolor": "#d8cbb2",
                     "axes.labelcolor": "#3e2a18", "xtick.color": "#8a755a",
                     "ytick.color": "#3e2a18", "text.color": "#3e2a18"})
fig, axes = plt.subplots(1, 2, figsize=(16, 6))
fig.patch.set_facecolor("#f7f2e7")
rows = summary[::-1]
for ax, key, title, color in [
    (axes[0], "avg_likes", "Avg likes per tagged post", "#b06a2c"),
    (axes[1], "posts_collected", "Tagged posts collected", "#7d8c5c"),
]:
    ax.set_facecolor("#fffdf7")
    for s in ax.spines.values():
        s.set_color("#d8cbb2")
    ax.grid(axis="x", color="#d8cbb2", alpha=.5)
    ax.barh([r["brand"] for r in rows], [r[key] for r in rows], color=color)
    for i, r in enumerate(rows):
        ax.text(r[key] * 1.02 + 5, i, f'{r[key]:,}', va="center", fontsize=11)
    ax.set_title(title, fontsize=15, loc="left")
    ax.set_xlim(0, max(r[key] for r in rows) * 1.25)
fig.suptitle(f"Tagged-post analytics · {len(entries)} posts · {analytics['window']}",
             fontsize=17, x=0.02, ha="left")
fig.tight_layout(rect=[0, 0, 1, 0.93])
out = f"{BASE}/static/assets/analytics-dashboard-light.png"
fig.savefig(out, dpi=110, facecolor=fig.get_facecolor())
open(f"{BASE}/assets_b64/analytics-dashboard-light.png.b64", "wb").write(
    base64.b64encode(open(out, "rb").read()))
print("chart saved", os.path.getsize(out))
