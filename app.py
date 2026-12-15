"""Buck Mason vs RRL — Instagram daily report & data analytics.

Flask app serving a responsive CSS-grid page:
- iPhone Duo closed (5.4" outer): single-column cards, 2-up KPIs
- iPhone Duo open (7.6" inner, wider than tall): side-by-side cards,
  shortened for the landscape height, 4-up KPIs
- iPad: 2-column cards, 2x2 / 4-up KPIs
- Studio Display / large desktop: wide grid, analytics beside leaders

Data lives in data.json (last-24-hours report), analytics.json
(rolling 30-day analytics) and accounts.json (tracked Instagram
accounts), updated daily / from the page. Templates read them on
each request, so updating the JSON updates the page.

Adding accounts: POST /accounts with brand + handle. If the
ADMIN_TOKEN environment variable is set, the form must include a
matching token, so a public deployment is not open to anyone.
Note: on Render's free tier the filesystem is ephemeral, so accounts
added on the live site survive restarts only with a persistent disk
or database; locally and in git, accounts.json is the source of truth.
"""

import base64
import json
import os
import re
import tempfile
from pathlib import Path

from flask import Flask, Response, abort, jsonify, redirect, render_template, request, send_from_directory, url_for

from storage import image_url

BASE = Path(__file__).resolve().parent
app = Flask(__name__)
app.jinja_env.globals["image_url"] = image_url


@app.after_request
def cache_headers(resp):
    if resp.mimetype == "text/html":
        resp.headers["Cache-Control"] = "no-cache"
    return resp
HANDLE_RE = re.compile(r"^@?[A-Za-z0-9._]{1,30}$")
DEFAULT_ACCOUNTS = [
    {"brand": "Buck Mason", "handle": "@buckmason"},
    {"brand": "Double RL / RRL", "handle": "@doublerl"},
]


_json_cache = {}


def load_json(name, default):
    path = BASE / name
    try:
        mtime = path.stat().st_mtime
    except OSError:
        return default
    hit = _json_cache.get(name)
    if hit and hit[0] == mtime:
        return hit[1]
    try:
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
        _json_cache[name] = (mtime, data)
        return data
    except (FileNotFoundError, json.JSONDecodeError):
        return default


def load_accounts():
    accounts = load_json("accounts.json", DEFAULT_ACCOUNTS)
    return accounts if isinstance(accounts, list) else DEFAULT_ACCOUNTS


def save_accounts(accounts):
    fd, tmp = tempfile.mkstemp(dir=BASE, suffix=".tmp")
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        json.dump(accounts, f, indent=2)
        f.write("\n")
    os.replace(tmp, BASE / "accounts.json")


def admin_ok():
    token = os.environ.get("ADMIN_TOKEN", "")
    return not token or request.form.get("token", "") == token


@app.route("/")
def index():
    report = load_json("data.json", {"posts": [], "window": {}})
    analytics = load_json("analytics.json", {"summary": []})
    summary = {row["brand"]: row for row in analytics.get("summary", [])}
    archive = load_json("archive.json", {"days": []})
    days = archive.get("days", [])[:7]
    seen, top_per_brand = set(), []
    for day in archive.get("days", []):
        for post in day.get("posts", []):
            if post.get("tagged") and post["brand"] not in seen:
                seen.add(post["brand"])
                top_per_brand.append({**post, "date": day["date"]})
    top_per_brand.sort(key=lambda x: x["likes"], reverse=True)
    return render_template(
        "index.html",
        report=report,
        posts=report.get("posts", []),
        window=report.get("window", {}),
        analytics=analytics,
        accounts=load_accounts(),
        trends=load_json("trends.json", {"category": [], "color": [], "material": []}),
        garments=sorted(load_json("garments.json", {}).get("entries", []),
                        key=lambda e: e.get("likes", 0), reverse=True),
        admin_required=bool(os.environ.get("ADMIN_TOKEN")),
        notice=request.args.get("notice", ""),
        rrl=summary.get("RRL", {}),
        buck=summary.get("Buck Mason", {}),
        days=days,
        top_per_brand=top_per_brand,
    )


@app.route("/accounts", methods=["POST"])
def add_account():
    if not admin_ok():
        return redirect(url_for("index", notice="Admin token required to add accounts."))
    brand = request.form.get("brand", "").strip()[:60]
    handle = request.form.get("handle", "").strip()
    if not brand or not HANDLE_RE.match(handle):
        return redirect(url_for("index", notice="Enter a brand name and a valid Instagram handle."))
    if not handle.startswith("@"):
        handle = "@" + handle
    accounts = load_accounts()
    if any(a["handle"].lower() == handle.lower() for a in accounts):
        return redirect(url_for("index", notice=f"{handle} is already tracked."))
    accounts.append({"brand": brand, "handle": handle})
    save_accounts(accounts)
    return redirect(url_for("index", notice=f"Added {brand} ({handle}). It joins the next daily report."))


@app.route("/accounts/<handle>/delete", methods=["POST"])
def delete_account(handle):
    if not admin_ok():
        return redirect(url_for("index", notice="Admin token required to remove accounts."))
    handle = "@" + handle.lstrip("@")
    accounts = [a for a in load_accounts() if a["handle"].lower() != handle.lower()]
    save_accounts(accounts)
    return redirect(url_for("index", notice=f"Removed {handle}."))


@app.route("/archive")
def archive():
    """Every collected day, retroactively filled from garments.json."""
    data = load_json("archive.json", {"days": []})
    return render_template("archive.html", days=data.get("days", []),
                           notice=request.args.get("notice", ""),
                           admin_required=bool(os.environ.get("ADMIN_TOKEN")))


@app.route("/archive/backfill", methods=["POST"])
def archive_backfill():
    """Fill the archive for the last month: rebuild it retroactively
    from every tagged garment record, and queue a collection backfill
    request the daily job picks up to hunt for any missing days."""
    if not admin_ok():
        return redirect(url_for("archive", notice="Admin token required."))
    import subprocess, sys
    subprocess.run([sys.executable, str(BASE / "make_archive.py")],
                   check=False, capture_output=True)
    request_path = BASE / "backfill-request.json"
    with open(request_path, "w", encoding="utf-8") as f:
        import datetime
        json.dump({"requested": True, "range_days": 30,
                   "requested_at": datetime.datetime.now(datetime.timezone.utc).isoformat()}, f)
    return redirect(url_for("archive",
        notice="Last month filled from saved records. Any missing days "
               "will be hunted down in the next daily collection."))


@app.route("/api/backfill-request")
def api_backfill_request():
    """Expose a queued Fill-last-month press so the daily job can poll it
    (Render's filesystem is ephemeral; same pattern as /api/accounts)."""
    return jsonify(load_json("backfill-request.json", {"requested": False}))


@app.route("/api/archive")
def api_archive():
    return jsonify(load_json("archive.json", {"days": []}))


@app.route("/images/<name>")
def serve_image(name):
    """Serve an asset image: local file if present, else decode the
    base64 copy in assets_b64/ (lets the repo stay text-only until
    images move to Cloudflare R2)."""
    if "/" in name or ".." in name:
        abort(404)
    local = BASE / "static" / "assets" / name
    if local.exists():
        resp = send_from_directory(local.parent, name)
        resp.headers["Cache-Control"] = "public, max-age=2592000, immutable"
        return resp
    encoded = BASE / "assets_b64" / (name + ".b64")
    if not encoded.exists():
        abort(404)
    mime = "image/png" if name.endswith(".png") else "image/jpeg"
    return Response(base64.b64decode(encoded.read_text()), mimetype=mime,
                    headers={"Cache-Control": "public, max-age=2592000, immutable"})


@app.route("/api/report")
def api_report():
    """Machine-readable last-24-hours report + 30-day analytics."""
    return jsonify(
        report=load_json("data.json", {}),
        analytics=load_json("analytics.json", {}),
        accounts=load_accounts(),
        trends=load_json("trends.json", {"category": [], "color": [], "material": []}),
        garments=sorted(load_json("garments.json", {}).get("entries", []),
                        key=lambda e: e.get("likes", 0), reverse=True),
    )


@app.route("/api/trends")
def api_trends():
    """Trending garments/colors/materials identified in collected posts."""
    return jsonify(
        trends=load_json("trends.json", {}),
        garments=load_json("garments.json", {}).get("entries", []),
    )


@app.route("/api/accounts")
def api_accounts():
    return jsonify(accounts=load_accounts())


@app.route("/healthz")
def healthz():
    return jsonify(status="ok")


if __name__ == "__main__":
    port = int(os.environ.get("PORT", "5000"))
    app.run(host="0.0.0.0", port=port)
