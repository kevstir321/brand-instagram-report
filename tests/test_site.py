"""Smoke tests: pages render, grid data present, page JS runs without errors.
Run: .venv/bin/python -m pytest tests/ -q   (needs node on PATH)
"""
import json, pathlib, re, subprocess, sys
sys.path.insert(0, str(pathlib.Path(__file__).parent.parent))
from app import app

client = app.test_client()

def test_pages_render():
    for route in ["/", "/archive", "/healthz", "/api/archive", "/api/accounts"]:
        assert client.get(route).status_code == 200, route

def test_grid_and_expand_markup():
    page = client.get("/").data.decode()
    for marker in ["tile-grid", "posts-data", "lb-prev", "lb-next",
                   "lightbox-embed", "data-range", "data-sort"]:
        assert marker in page, marker

def test_posts_data_is_valid_json():
    page = client.get("/").data.decode()
    data = re.search(r'id="posts-data"[^>]*>(.*?)</script>', page, re.S).group(1)
    posts = json.loads(data)
    assert len(posts) > 50
    assert all(p.get("tagged") for p in posts)

def test_page_js_runs():
    page = client.get("/").data.decode()
    js = re.findall(r"<script>(.*?)</script>", page, re.S)[-1]
    data = re.search(r'id="posts-data"[^>]*>(.*?)</script>', page, re.S).group(1)
    pathlib.Path("/tmp/page.js").write_text(js)
    pathlib.Path("/tmp/posts.json").write_text(data)
    out = subprocess.run(["node", "test_page_js.js"], capture_output=True, text=True,
                         cwd=pathlib.Path(__file__).parent.parent)
    assert "SCRIPT RAN OK" in out.stdout, out.stdout + out.stderr

def test_drawer_clickables_and_reel_embed():
    page = client.get("/").data.decode()
    # Preview image links out, reels embed like posts, drawer stats are buttons
    assert 'id="lightbox-img-link"' in page
    assert r"\/(p|reel|reels)\/" in page
    assert "data-land-type" in page

def test_no_duplicate_toolbars():
    page = client.get("/").data.decode()
    assert page.count('aria-label="Post size"') == 1
    assert page.count('id="lightbox"') == 1
    assert page.count('id="tile-grid"') == 1

def test_api_endpoints():
    for route in ["/api/report", "/api/trends", "/api/backfill-request"]:
        assert client.get(route).status_code == 200, route
    accounts = client.get("/api/accounts").get_json()
    assert len(accounts.get("accounts", accounts)) >= 9

def test_image_serving():
    page = client.get("/").data.decode()
    import re as _re
    m = _re.search(r'"preview":\s*"([^"]+)"', page)
    assert m and client.get("/images/" + m.group(1)).status_code == 200
    assert client.get("/images/nope-missing.jpg").status_code == 404
    assert client.get("/images/favicon.png").status_code == 200
