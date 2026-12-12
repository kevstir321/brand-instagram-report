# Buck Mason vs RRL — Instagram Daily Report & Analytics

Flask app ranking the last 24 hours of Instagram posts from
Buck Mason (@buckmason) and Double RL / RRL (@doublerl) by likes,
with post previews and 30 days of data analytics by date.

## Stack

- **Flask** (`app.py`) serving a Jinja template (`templates/index.html`)
- **Responsive CSS grid** (12-column) tuned for iPhone Duo (closed and open), iPad, and
  Apple Studio Display / large desktop
- Data in `data.json` (last 24 hours) and `analytics.json` (30 days),
  read on each request — update the JSON, the page updates
- Charts generated with Python + Matplotlib (`make_analytics_light.py`)
- JSON API at `/api/report`, health check at `/healthz`

## Run locally

```sh
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/python app.py
# open http://localhost:5000
```

## Deploy on Render

`render.yaml` defines a Python web service:

1. Push this folder to a GitHub repository (branch: `main`).
2. In Render: **New → Blueprint**, connect the repository, apply.
   Or **New → Web Service** with build command
   `pip install -r requirements.txt` and start command
   `gunicorn app:app`.
3. Render assigns a `*.onrender.com` URL. Every push to `main`
   redeploys automatically.

Note: Render's free web-service tier spins down when idle, so the
first load after a quiet period can take ~30–60 seconds. A paid
instance stays awake.

## Updating the report

Edit `data.json` / `analytics.json`, replace preview images under
`static/assets/`, regenerate charts if needed, then commit and push.

## Adding accounts

The page has a **Tracked accounts** section with an add-account form
(brand name + Instagram handle) and remove buttons. Accounts are
stored in `accounts.json` and exposed at `/api/accounts`. New
accounts join the next daily collection, ranking, and analytics.

Set the `ADMIN_TOKEN` environment variable on Render to require a
token in the add form, so the public page cannot be edited by anyone.
On Render's free tier the filesystem is ephemeral: accounts added on
the live site are lost on redeploy/restart unless you add a
persistent disk or database, or commit them back to `accounts.json`
in git.

## Garment trend tracking

Every collected post's garment is identified (from the preview image
and caption) and tagged in `garments.json` with category, color, and
material — e.g. denim jeans / indigo / denim, sweater / red / wool.
`make_trends.py` aggregates those tags into `trends.json` and the
"What's trending" chart (frequency + average likes per tag), shown
on the page and at `/api/trends`. The daily job tags new posts, so
trends build up over time; tags only claim what is visible or stated
in the caption.

## Images on Cloudflare R2

Preview and chart images serve from `static/assets/` by default.
To store them in Cloudflare R2 instead:

1. Create an R2 bucket (e.g. `brand-instagram-report`) and an R2 API
   token with read/write access to it. Optionally attach a custom
   domain for clean image URLs.
2. Set `R2_PUBLIC_URL`, `R2_ACCOUNT_ID`, `R2_BUCKET`,
   `R2_ACCESS_KEY_ID`, and `R2_SECRET_ACCESS_KEY` in Render's
   environment settings (declared in `render.yaml`).
3. Run `python upload_images.py` once to upload existing images.
   New daily previews upload the same way via `storage.upload_image`.

With `R2_PUBLIC_URL` set, the page serves images from Cloudflare's
CDN; without it, it falls back to local files automatically. R2 has
no egress fees, which suits image-heavy daily reports.
