import json, os, statistics
from datetime import date
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.dates as mdates

OUT = os.path.expanduser("~/workspace/brand-instagram-report/assets")
os.makedirs(OUT, exist_ok=True)

rrl = [
    ("2026-11-13", 2500, 9), ("2026-11-14", 2500, 7), ("2026-11-18", 3700, 29),
    ("2026-11-19", 1500, 12), ("2026-11-20", 1500, 3), ("2026-11-21", 2200, 11),
    ("2026-11-22", 2100, 12), ("2026-11-26", 3700, 35), ("2026-11-28", 3200, 42),
    ("2026-11-29", 2800, 16), ("2026-12-03", 3300, 12), ("2026-12-05", 4000, 22),
    ("2026-12-06", 1300, 3), ("2026-12-08", 2500, 8), ("2026-12-09", 930, 2),
    ("2026-12-10", 3800, 31), ("2026-12-11", 3000, 11), ("2026-12-12", 4300, 10),
]
buck = [
    ("2026-11-14", 2900, 37), ("2026-11-19", 1000, 29),
    ("2026-11-24", 2700, 70), ("2026-12-10", 1600, 41),
]
followers = {"RRL": 387401, "Buck Mason": 357052}

def stats(rows, name):
    likes = [r[1] for r in rows]; comments = [r[2] for r in rows]
    return {
        "brand": name, "posts_collected": len(rows),
        "total_likes": sum(likes), "avg_likes": round(statistics.mean(likes)),
        "median_likes": int(statistics.median(likes)), "top_likes": max(likes),
        "avg_comments": round(statistics.mean(comments), 1),
        "total_comments": sum(comments),
        "avg_like_rate_pct": round(statistics.mean(likes) / followers[name] * 100, 2),
        "followers": followers[name],
    }

summary = [stats(rrl, "RRL"), stats(buck, "Buck Mason")]
print(json.dumps(summary, indent=2))
with open(os.path.expanduser("~/workspace/brand-instagram-report/analytics.json"), "w") as f:
    json.dump({"window": "2026-11-13 to 2026-12-13", "summary": summary,
               "rrl": rrl, "buck_mason": buck}, f, indent=2)

plt.rcParams.update({"font.family": "DejaVu Sans", "axes.edgecolor": "#d8cbb2",
                     "axes.labelcolor": "#3e2a18", "xtick.color": "#8a755a",
                     "ytick.color": "#8a755a", "text.color": "#3e2a18"})
fig, axes = plt.subplots(2, 2, figsize=(16, 10))
fig.patch.set_facecolor("#f7f2e7")
for ax in axes.flat:
    ax.set_facecolor("#fffdf7")
    for s in ax.spines.values():
        s.set_color("#d8cbb2")
    ax.grid(color="#d8cbb2", alpha=.45, linewidth=.7)

def dates(rows):
    return [date.fromisoformat(r[0]) for r in rows]

# 1 likes by date
ax = axes[0, 0]
ax.plot(dates(rrl), [r[1] for r in rrl], "o-", color="#b06a2c", lw=2.5, ms=7, label="RRL")
ax.plot(dates(buck), [r[1] for r in buck], "s-", color="#7d8c5c", lw=2.5, ms=7, label="Buck Mason")
ax.set_title("Likes by post date", fontsize=16, loc="left", color="#3e2a18")
ax.set_ylabel("Likes")
ax.xaxis.set_major_locator(mdates.DayLocator(interval=7))
ax.xaxis.set_major_formatter(mdates.DateFormatter("%b %d"))
for label in ax.get_xticklabels():
    label.set_rotation(30); label.set_ha("right")
ax.legend(frameon=False, labelcolor="#3e2a18")

# 2 avg vs median
ax = axes[0, 1]
brands = ["RRL", "Buck Mason"]; x = range(2)
ax.bar([i-.2 for i in x], [s["avg_likes"] for s in summary], width=.4, color="#b06a2c", label="Average")
ax.bar([i+.2 for i in x], [s["median_likes"] for s in summary], width=.4, color="#7d8c5c", label="Median")
for i, s in enumerate(summary):
    ax.text(i-.2, s["avg_likes"]+70, f'{s["avg_likes"]:,}', ha="center", fontsize=12)
    ax.text(i+.2, s["median_likes"]+70, f'{s["median_likes"]:,}', ha="center", fontsize=12)
ax.set_xticks(list(x)); ax.set_xticklabels(brands, fontsize=14, color="#3e2a18")
ax.set_title("Average vs median likes per post", fontsize=16, loc="left")
ax.set_ylabel("Likes"); ax.legend(frameon=False, labelcolor="#3e2a18")
ax.set_ylim(0, 3200)

# 3 posts collected per week (weeks starting Nov 12)
ax = axes[1, 0]
weeks = [("Nov 12", date(2026,11,12), date(2026,11,18)), ("Nov 19", date(2026,11,19), date(2026,11,25)),
         ("Nov 26", date(2026,11,26), date(2026,12,2)), ("Dec 3", date(2026,12,3), date(2026,12,9)),
         ("Dec 10", date(2026,12,10), date(2026,12,13))]
for rows, color, label, off in [(rrl, "#b06a2c", "RRL", -.2), (buck, "#7d8c5c", "Buck Mason", .2)]:
    counts = [sum(1 for r in rows if a <= date.fromisoformat(r[0]) <= b) for _, a, b in weeks]
    ax.bar([i+off for i in range(len(weeks))], counts, width=.4, color=color, label=label)
    for i, c in enumerate(counts):
        ax.text(i+off, c+.12, str(c), ha="center", fontsize=12)
ax.set_xticks(range(len(weeks))); ax.set_xticklabels([w[0] for w in weeks])
ax.set_title("Posts collected per week", fontsize=16, loc="left")
ax.set_ylabel("Posts"); ax.legend(frameon=False, labelcolor="#3e2a18"); ax.set_ylim(0, 7.5)

# 4 comments vs likes
ax = axes[1, 1]
ax.scatter([r[1] for r in rrl], [r[2] for r in rrl], s=110, color="#b06a2c", label="RRL", edgecolors="#f7f2e7")
ax.scatter([r[1] for r in buck], [r[2] for r in buck], s=110, marker="s", color="#7d8c5c", label="Buck Mason", edgecolors="#f7f2e7")
ax.annotate("Buck x Sierra\n70 comments", (2700, 70), xytext=(1500, 62),
            arrowprops=dict(arrowstyle="->", color="#8a755a"), fontsize=11, color="#3e2a18")
ax.set_title("Comments vs likes (each dot = one post)", fontsize=16, loc="left")
ax.set_xlabel("Likes"); ax.set_ylabel("Comments")
ax.legend(frameon=False, labelcolor="#3e2a18")

fig.suptitle("Buck Mason vs RRL — Instagram analytics · Nov 13–Dec 13, 2026",
             fontsize=22, color="#3e2a18", x=.06, ha="left")
fig.text(.06, .02, "Collected public posts only (RRL n=18, Buck Mason n=4). Older posts have had more time to collect likes. Rounded counts shown as collected.",
         fontsize=12, color="#8a755a")
plt.tight_layout(rect=[0, .04, 1, .94])
fig.savefig(f"{OUT}/analytics-dashboard-light.png", dpi=130, facecolor=fig.get_facecolor())
print("saved", f"{OUT}/analytics-dashboard-light.png")
