"""Build archive.json retroactively from garments.json + daily reports.

Groups every tagged post by date so the /archive page can scroll back
through all collected days, including days before the archive existed.
Likes are as collected (older counts may be rounded as shown publicly).
"""
import json, os
from collections import defaultdict

BASE = os.path.expanduser("~/workspace/brand-instagram-report")
PREVIEWS = {
    "https://www.instagram.com/p/Dg0UNk5kY78/": "rrl-studded-denim.jpg",
    "https://www.instagram.com/p/Dg2a2voEYIx/": "rrl-holiday-flagship.jpg",
    "https://www.instagram.com/p/Dgxo6f-mIFH/": "buck-mason-knit-lookbook.jpg",
}

with open(f"{BASE}/garments.json") as f:
    entries = json.load(f)["entries"]

by_date = defaultdict(list)
for e in entries:
    by_date[e["date"]].append({
        "brand": e["brand"], "item": e["item"], "category": e["category"],
        "color": e["color"], "material": e["material"], "likes": e["likes"],
        "url": e["url"], "preview": e.get("preview") or PREVIEWS.get(e["url"], ""),
        "poster": e.get("poster", ""),
    })

days = []
for date in sorted(by_date, reverse=True):
    posts = sorted(by_date[date], key=lambda p: p["likes"], reverse=True)
    for i, p in enumerate(posts, 1):
        p["rank"] = i
    days.append({"date": date, "posts": posts,
                 "total_likes": sum(p["likes"] for p in posts)})

with open(f"{BASE}/archive.json", "w") as f:
    json.dump({"days": days}, f, indent=2)
print(f"archive: {len(days)} days, {len(entries)} posts, "
      f"{days[-1]['date']} to {days[0]['date']}")
