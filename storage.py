"""Image storage: local static files today, Cloudflare R2 when configured.

Set these environment variables (on Render) to switch preview/chart
images to Kev's Cloudflare R2 bucket:
  R2_PUBLIC_URL        e.g. https://images.example.com  (custom domain
                       or the bucket's r2.dev public URL)
  R2_ACCOUNT_ID        Cloudflare account ID
  R2_BUCKET            bucket name, e.g. brand-instagram-report
  R2_ACCESS_KEY_ID     R2 API token access key
  R2_SECRET_ACCESS_KEY R2 API token secret

With R2_PUBLIC_URL set, image_url() serves from Cloudflare; without
it, images serve from the local static/assets folder. Uploads use
R2's S3-compatible API via boto3 (see upload_images.py).
"""

import os
from pathlib import Path

BASE = Path(__file__).resolve().parent
ASSETS = BASE / "static" / "assets"


def image_url(filename):
    """Public URL for an asset image, Cloudflare R2 if configured."""
    name = Path(filename).name
    public = os.environ.get("R2_PUBLIC_URL", "").rstrip("/")
    if public:
        return f"{public}/{name}"
    return f"/images/{name}"


def r2_client():
    import boto3  # imported lazily so local dev needs no AWS SDK

    account = os.environ["R2_ACCOUNT_ID"]
    return boto3.client(
        "s3",
        endpoint_url=f"https://{account}.r2.cloudflarestorage.com",
        aws_access_key_id=os.environ["R2_ACCESS_KEY_ID"],
        aws_secret_access_key=os.environ["R2_SECRET_ACCESS_KEY"],
        region_name="auto",
    )


def upload_image(path, key=None):
    """Upload one image file to R2 and return its public URL."""
    path = Path(path)
    key = key or path.name
    content_types = {".jpg": "image/jpeg", ".jpeg": "image/jpeg",
                     ".png": "image/png", ".webp": "image/webp"}
    r2_client().upload_file(
        str(path), os.environ["R2_BUCKET"], key,
        ExtraArgs={"ContentType": content_types.get(path.suffix.lower(),
                                                   "application/octet-stream"),
                   "CacheControl": "public, max-age=31536000, immutable"},
    )
    return image_url(key)


def upload_all_assets():
    """Upload every image in static/assets to R2. Returns public URLs."""
    urls = []
    for path in sorted(ASSETS.iterdir()):
        if path.suffix.lower() in {".jpg", ".jpeg", ".png", ".webp"}:
            urls.append(upload_image(path))
    return urls
