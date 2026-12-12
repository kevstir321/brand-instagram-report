"""Upload all local asset images to Cloudflare R2.

Usage (with R2_* environment variables set):
    python upload_images.py
"""
from storage import upload_all_assets

if __name__ == "__main__":
    for url in upload_all_assets():
        print(url)
