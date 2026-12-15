import json, re, subprocess, time, pathlib, sys
BASE=pathlib.Path.home()/"workspace/brand-instagram-report"
ACCT="17841463955537928"
def run(args):
    r=subprocess.run(["instagram-cli"]+args,capture_output=True,text=True,timeout=120)
    try: return json.loads(r.stdout)
    except Exception: return {"_error":r.stdout[:300]+r.stderr[:300]}
def code(url):
    m=re.search(r"/(?:p|reel)/([A-Za-z0-9_-]+)",url or ""); return m.group(1) if m else None

data=json.load(open(BASE/"garments.json")); entries=data["entries"]
sel=[e for e in entries if e.get("tagged")]
posters=sorted(set(e["poster"] for e in sel))
matched=stored=failures=0; sample=None
for i,poster in enumerate(posters):
    todo=[e for e in sel if e["poster"]==poster and "top_comments" not in e]
    if not todo:
        matched+=len([e for e in sel if e["poster"]==poster]); continue
    handle=poster.lstrip("@")
    d=run(["posts","--account-id",ACCT,"--username",handle,"--limit","50"])
    posts=d.get("posts") or []
    if not posts:
        failures+=len(todo); print(i+1,poster,"no posts",str(d)[:120],flush=True); time.sleep(0.5); continue
    by={code(p.get("url")):p for p in posts if code(p.get("url"))}
    for e in todo:
        p=by.get(code(e["url"]))
        if not p or not p.get("post_id"):
            failures+=1; continue
        matched+=1; e["media_id"]=str(p["post_id"])
        c=run(["fetch-post-comments","--account-id",ACCT,"--media-id",str(p["post_id"])])
        comments=[]
        for grp in c.get("post_groups") or []: comments += grp.get("comments") or []
        if isinstance(comments,dict): comments=comments.get("comments") or []
        top=[]
        comments.sort(key=lambda c:-(c.get('like_count') or 0))
        for cm in comments[:20]:
            if not isinstance(cm,dict): continue
            user=cm.get("author_name") or cm.get("username") or cm.get("author_username") or cm.get("user") or (cm.get("author") or {}).get("username") or ""
            text=cm.get("text") or cm.get("comment_text") or cm.get("body") or ""
            if text: top.append({"user":str(user),"text":str(text)[:200],"likes":cm.get("like_count") or 0})
        e["top_comments"]=top
        if top:
            stored+=1
            if not sample: sample=(poster,top[0])
        time.sleep(0.4)
    json.dump(data,open(BASE/"garments.json","w"),indent=2)
    print(i+1,"/",len(posters),poster,"matched",matched,"stored",stored,"fail",failures,flush=True)
    time.sleep(0.5)
json.dump(data,open(BASE/"garments.json","w"),indent=2)
print("RESULT matched",matched,"/",len(sel),"stored",stored,"failures",failures)
print("SAMPLE",sample)
