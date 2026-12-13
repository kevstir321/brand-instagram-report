"""Immediate tagged-post backfill from Kev's DripDrop inspo API."""
import base64, json, os, urllib.request
from datetime import date, timedelta

BASE = os.path.expanduser("~/workspace/brand-instagram-report")
API = "https://dripdrop-5mv4.onrender.com/api/inspo/winners/day?date={}"
TOPIC_BRAND = {
    "buckmason": "Buck Mason", "doublerl": "Double RL / RRL",
    "drakesdiary": "Drake's", "ironheartdenim": "Iron Heart",
    "fullcountofficial": "Fullcount", "merzbschwanen": "Merz b. Schwanen",
    "3sixteen": "3sixteen", "goodarthlywd": "Good Art HLYWD",
    "wythenewyork": "Wythe New York",
}

def get_json(url):
    with urllib.request.urlopen(url, timeout=60) as r:
        return json.load(r)

with open(f"{BASE}/garments.json") as f:
    garments = json.load(f)
seen = {e["url"] for e in garments["entries"]}
added = []
today = date(2026, 12, 13)
for offset in range(1, 31):
    day = today - timedelta(days=offset)
    try:
        data = get_json(API.format(day.isoformat()))
    except Exception as e:
        print(day, "ERR", e); continue
    for w in data.get("winners", []):
        topic = w.get("topic")
        if topic not in TOPIC_BRAND or not w.get("url") or w["url"] in seen:
            continue
        seen.add(w["url"])
        handle = w.get("handle") or "unknown"
        shortcode = w.get("shortcode") or ""
        preview = ""
        if shortcode:
            preview = f"tagged-{topic}-{shortcode}.jpg"
            dest = f"{BASE}/static/assets/{preview}"
            if not os.path.exists(dest):
                try:
                    req = urllib.request.Request(
                        f"https://www.instagram.com/p/{shortcode}/media/?size=l",
                        headers={"User-Agent": "Mozilla/5.0"})
                    blob = urllib.request.urlopen(req, timeout=30).read()
                    if blob[:2] == b"\xff\xd8" and len(blob) > 5000:
                        open(dest, "wb").write(blob)
                        open(f"{BASE}/assets_b64/{preview}.b64", "wb").write(
                            base64.b64encode(blob))
                    else:
                        preview = ""
                except Exception:
                    preview = ""
        entry = {
            "date": (w.get("posted_at") or day.isoformat())[:10],
            "brand": TOPIC_BRAND[topic],
            "poster": f"@{handle}",
            "item": f"Tagged look by @{handle}",
            "category": "tagged outfit", "color": "to tag", "material": "to tag",
            "likes": max(w.get("likes") or 0, 0),
            "comments": w.get("comments") or 0,
            "url": w["url"], "preview": preview, "tagged": True,
        }
        garments["entries"].append(entry); added.append(entry)
    print(day, "total added so far", len(added))

garments["entries"].sort(key=lambda e: e["date"])
with open(f"{BASE}/garments.json", "w") as f:
    json.dump(garments, f, indent=2)
from collections import Counter
print("ADDED", len(added), Counter(e["brand"] for e in added))
print("with previews", sum(1 for e in added if e["preview"]))
json.dump(added, open("/tmp/backfilled.json", "w"), indent=2)
