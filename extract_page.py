import pathlib, re, json
from app import app
page = app.test_client().get('/').data.decode()
js = re.findall(r"<script>(.*?)</script>", page, re.S)[-1]
data = re.search(r'id="posts-data"[^>]*>(.*?)</script>', page, re.S).group(1)
pathlib.Path("/tmp/page.js").write_text(js)
pathlib.Path("/tmp/posts.json").write_text(data)
print("posts in data:", len(json.loads(data)))
