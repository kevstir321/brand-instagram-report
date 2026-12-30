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
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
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
        tracked_meta=load_json("tracked_meta.json", {}).get("accounts", {}),
        tracked_meta_as_of=load_json("tracked_meta.json", {}).get("as_of", ""),
        brand_index=load_json("brand_index.json", {}).get("brands", []),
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


@app.route("/review")
def review():
    """Confirm/deny garment identification, one post at a time.

    Decisions live in the browser (localStorage) and are exported as
    JSON for Muse to apply permanently — Render's filesystem is
    ephemeral and the app holds no GitHub token, so nothing is
    written server-side here.
    """
    garments = load_json("garments.json", {})
    return render_template(
        "review.html",
        entries=garments.get("entries", []),
        taxonomy=garments.get("taxonomy", {}),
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
    days = data.get("days", []) if isinstance(data, dict) else []
    # Newer days (Dec 26-27) were published without total_likes; the
    # template formats it, and formatting Jinja Undefined 500s the page.
    # Compute/default every field the template formats, defensively.
    for day in days:
        posts = day.get("posts", []) if isinstance(day, dict) else []
        if not isinstance(day.get("total_likes"), (int, float)):
            day["total_likes"] = sum(
                p.get("likes", 0) for p in posts
                if isinstance(p, dict) and isinstance(p.get("likes"), (int, float)))
        for post in posts:
            if isinstance(post, dict) and not isinstance(post.get("likes"), (int, float)):
                post["likes"] = 0
    return render_template("archive.html", days=days,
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



# --- Instagram account search (best-effort, unauthenticated) ---
# Instagram has no free public search API. This tries Instagram's own
# public web endpoints server-side with the public web app id; Instagram
# may rate-limit/block datacenter IPs (Render), in which case we return
# available=false and the page falls back to manual handle entry.
_IG_HEADERS = {
    "x-ig-app-id": "936619743392459",  # Instagram's public web app id
    "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
                  "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Safari/537.36",
    "Accept": "application/json",
}
_ig_cache = {}   # query -> (expires_at, payload)
_ig_hits = {}    # ip -> [timestamps] simple rate limit

def _ig_get(url):
    req = urllib.request.Request(url, headers=_IG_HEADERS)
    with urllib.request.urlopen(req, timeout=4) as resp:
        return json.loads(resp.read().decode("utf-8", "replace"))

def _ig_user(u):
    if not isinstance(u, dict) or not u.get("username"):
        return None
    return {
        "username": u["username"],
        "name": u.get("full_name") or u["username"],
        "avatar": u.get("profile_pic_url") or "",
        "followers": u.get("follower_count"),
        "verified": bool(u.get("is_verified")),
    }

@app.route("/api/instagram-search")
def api_instagram_search():
    q = request.args.get("q", "").strip().lstrip("@")[:40]
    if len(q) < 3:
        return jsonify(available=True, results=[])
    now = time.time()
    ip = request.remote_addr or "?"
    hits = [t for t in _ig_hits.get(ip, []) if now - t < 60]
    if len(hits) >= 30:
        return jsonify(available=False, results=[], error="rate_limited"), 429
    hits.append(now); _ig_hits[ip] = hits
    cached = _ig_cache.get(q.lower())
    if cached and cached[0] > now:
        return jsonify(cached[1])
    results, available = [], False
    # 1) Top search (real search-as-you-type, when Instagram allows it)
    try:
        data = _ig_get("https://www.instagram.com/web/search/topsearch/?"
                       + urllib.parse.urlencode({"query": q}))
        for row in (data.get("users") or [])[:8]:
            user = _ig_user((row or {}).get("user") or row)
            if user:
                results.append(user)
        available = True
    except Exception:
        pass
    # 2) Exact-handle profile lookup fallback
    if not results and HANDLE_RE.match(q):
        try:
            data = _ig_get("https://www.instagram.com/api/v1/users/web_profile_info/?"
                           + urllib.parse.urlencode({"username": q}))
            user = _ig_user(((data.get("data") or {}).get("user")) or {})
            if user:
                u = (data.get("data") or {}).get("user") or {}
                edge = u.get("edge_followed_by") or {}
                if isinstance(edge.get("count"), int):
                    user["followers"] = edge["count"]
                results = [user]
            available = True
        except urllib.error.HTTPError as e:
            available = e.code == 404  # 404 = searched fine, no such handle
        except Exception:
            pass
    payload = {"available": available, "results": results}
    _ig_cache[q.lower()] = (now + 300, payload)
    return jsonify(payload)


_commits_cache = {}


def _recent_commits(slug):
    """Last 5 main commits from GitHub's public API (repo is public).

    Each push to main auto-deploys on Render, so recent commits are the
    deployment history. Unauthenticated, cached 5 minutes, short
    timeout, graceful empty list on any failure. No secrets involved.
    """
    now = time.time()
    hit = _commits_cache.get(slug)
    if hit and now - hit[0] < 300:
        return hit[1]
    url = f"https://api.github.com/repos/{slug}/commits?sha=main&per_page=5"
    req = urllib.request.Request(url, headers={
        "Accept": "application/vnd.github+json",
        "User-Agent": "brand-instagram-report-deploy-panel",
    })
    try:
        with urllib.request.urlopen(req, timeout=4) as resp:
            data = json.loads(resp.read().decode("utf-8"))
    except Exception:
        return hit[1] if hit else []
    recent = []
    for c in data if isinstance(data, list) else []:
        sha = c.get("sha", "")
        info = c.get("commit", {})
        recent.append({
            "sha": sha,
            "short": sha[:7],
            "message": (info.get("message") or "").splitlines()[0][:120],
            "date": (info.get("author") or {}).get("date"),
            "url": c.get("html_url"),
        })
    _commits_cache[slug] = (now, recent)
    return recent


@app.route("/api/deploy-info")
def api_deploy_info():
    """Deployment insights for the bottom-right Deploy panel.

    Read-only and secret-free: live commit/branch/service come from
    Render's default env vars (RENDER_GIT_COMMIT etc., see
    render.com/docs/environment-variables) when present; locally they
    are simply absent. There is deliberately no deploy trigger here —
    Render manual deploys need an API key/deploy hook, which we do
    not expose in a public endpoint. Pushing to main auto-deploys.
    """
    report = load_json("data.json", {"posts": [], "window": {}})
    archive = load_json("archive.json", {"days": []})
    days = archive.get("days", []) if isinstance(archive, dict) else []
    window = report.get("window", {}) if isinstance(report, dict) else {}
    commit = os.environ.get("RENDER_GIT_COMMIT", "")
    slug = os.environ.get("RENDER_GIT_REPO_SLUG") or "kevstir321/brand-instagram-report"
    recent = _recent_commits(slug)
    latest = recent[0] if recent else None
    return jsonify(
        latest_commit=latest,
        recent_deployments=recent,
        up_to_date=(commit == latest["sha"]) if (commit and latest) else None,
        health="ok",
        commit=commit or None,
        commit_short=commit[:7] if commit else None,
        branch=os.environ.get("RENDER_GIT_BRANCH") or None,
        repo_slug=os.environ.get("RENDER_GIT_REPO_SLUG") or "kevstir321/brand-instagram-report",
        service_name=os.environ.get("RENDER_SERVICE_NAME") or None,
        service_type=os.environ.get("RENDER_SERVICE_TYPE") or None,
        instance_id=os.environ.get("RENDER_INSTANCE_ID") or None,
        external_url=os.environ.get("RENDER_EXTERNAL_URL") or None,
        on_render=bool(os.environ.get("RENDER")),
        data_window=window.get("label"),
        data_updated=window.get("updated"),
        latest_day=days[0].get("date") if days else None,
        archive_days=len(days),
        archive_posts=sum(len(d.get("posts", [])) for d in days),
        tracked_brands=len(load_accounts()),
        server_time=datetime.now(timezone.utc).isoformat(timespec="seconds"),
    )

@app.route("/healthz")
def healthz():
    return jsonify(status="ok")


if __name__ == "__main__":
    port = int(os.environ.get("PORT", "5000"))
    app.run(host="0.0.0.0", port=port)
