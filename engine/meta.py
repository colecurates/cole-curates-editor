"""Instagram + Facebook Page connection (Meta Graph API, Facebook Login for Business).

Setup is a Meta developer app that stays in Development mode: Meta lets an app's own admins use every permission on
their own accounts without App Review. Cole pastes App ID, App Secret and a short-lived user token from the Graph API
Explorer into Studio; we swap it for a 60-day token and then a Page token (which doesn't expire while she stays admin).

What this does:
- publish_instagram / publish_facebook: upload the exported mp4 straight from this Mac (resumable upload, no public URL)
- sync: followers + the last 50 Reels with views, likes, comments, shares, saves, watch time -> posts.json
Secrets live in settings.json (chmod 600), never in social/*.json.
"""
import time
from pathlib import Path

import httpx

API = "v27.0"
GRAPH = f"https://graph.facebook.com/{API}"
SCOPES = ["pages_show_list", "pages_read_engagement", "pages_manage_posts", "read_insights", "business_management",
          "instagram_basic", "instagram_content_publish", "instagram_manage_insights"]


class MetaError(RuntimeError):
    pass


def _settings():
    from . import projects as P
    return P.settings()


def _save(meta):
    from . import projects as P
    s = P.settings()
    s["meta"] = meta
    P.save_settings(s)


def creds():
    return _settings().get("meta") or {}


def _check(r):
    try:
        data = r.json()
    except ValueError:
        raise MetaError(f"Meta answered {r.status_code}: {r.text[:200]}")
    if isinstance(data, dict) and data.get("error"):
        e = data["error"]
        msg = e.get("error_user_msg") or e.get("message") or str(e)
        if e.get("code") == 190:
            msg = "Your Meta login expired or was revoked. Make a new token and connect again. (" + msg + ")"
        raise MetaError(msg)
    if r.status_code >= 400:
        raise MetaError(f"Meta answered {r.status_code}: {r.text[:200]}")
    return data


def _get(path, token, **params):
    with httpx.Client(timeout=60) as c:
        return _check(c.get(f"{GRAPH}/{path.lstrip('/')}", params={**params, "access_token": token}))


def _post(path, token, **data):
    with httpx.Client(timeout=120) as c:
        return _check(c.post(f"{GRAPH}/{path.lstrip('/')}", data={**data, "access_token": token}))


def status():
    m = creds()
    if not m.get("page_token"):
        return {"connected": False, "app_id": m.get("app_id", ""), "has_secret": bool(m.get("app_secret")), "scopes": SCOPES}
    return {"connected": True, "app_id": m.get("app_id", ""), "has_secret": True, "page_name": m.get("page_name"),
            "page_id": m.get("page_id"), "ig_username": m.get("ig_username"), "ig_id": m.get("ig_id"),
            "pages": m.get("pages", []), "user_expires": m.get("user_expires"), "last_sync": m.get("last_sync"),
            "scopes": SCOPES}


def connect(app_id, app_secret, short_token, page_id=None):
    """Exchange the Explorer token for long-lived tokens and find the Page + its Instagram account."""
    m = creds()
    app_id = (app_id or m.get("app_id") or "").strip()
    app_secret = (app_secret or m.get("app_secret") or "").strip()
    short_token = (short_token or "").strip()
    if not (app_id and app_secret and short_token):
        raise MetaError("Paste your App ID, App Secret and the token from the Graph API Explorer.")
    with httpx.Client(timeout=60) as c:
        ex = _check(c.get(f"{GRAPH}/oauth/access_token", params={
            "grant_type": "fb_exchange_token", "client_id": app_id, "client_secret": app_secret, "fb_exchange_token": short_token}))
    user_token = ex["access_token"]
    pages = _get("me/accounts", user_token, fields="id,name,access_token,instagram_business_account{id,username,followers_count}",
                 limit=50).get("data", [])
    if not pages:
        raise MetaError("No Facebook Pages came back. Make sure you ticked pages_show_list and chose your Page when Facebook asked which Pages to allow.")
    pick = next((p for p in pages if p["id"] == page_id), None) or next((p for p in pages if p.get("instagram_business_account")), pages[0])
    ig = pick.get("instagram_business_account") or {}
    meta = {"app_id": app_id, "app_secret": app_secret, "user_token": user_token,
            "user_expires": time.time() + int(ex.get("expires_in") or 60 * 86400),
            "page_id": pick["id"], "page_name": pick["name"], "page_token": pick["access_token"],
            "ig_id": ig.get("id"), "ig_username": ig.get("username"),
            "pages": [{"id": p["id"], "name": p["name"], "ig": (p.get("instagram_business_account") or {}).get("username")} for p in pages],
            "connected_at": time.time()}
    _save(meta)
    st = status()
    if not ig:
        st["warning"] = ("Facebook is connected, but this Page has no Instagram professional account linked. Switch Instagram to "
                         "Creator or Business and link it to the Page in Accounts Center, then connect again.")
    return st


def disconnect():
    m = creds()
    _save({"app_id": m.get("app_id", ""), "app_secret": m.get("app_secret", "")})
    return status()


def _need(kind):
    m = creds()
    if not m.get("page_token"):
        raise MetaError("Connect Instagram & Facebook first (Growth → My accounts).")
    if kind == "ig" and not m.get("ig_id"):
        raise MetaError("No Instagram professional account is linked to your Facebook Page yet.")
    return m


def _upload(url, token, path):
    size = Path(path).stat().st_size
    with open(path, "rb") as f, httpx.Client(timeout=httpx.Timeout(600, connect=30)) as c:
        r = c.post(url, content=f, headers={"Authorization": f"OAuth {token}", "offset": "0", "file_size": str(size),
                                            "Content-Type": "application/octet-stream"})
    return _check(r)


def publish_instagram(video, caption, prog=lambda *a: None):
    m = _need("ig")
    token, ig = m["page_token"], m["ig_id"]
    if not Path(video or "").exists():
        raise MetaError("The video file for this post is missing. Export it again in Studio.")
    prog("Starting the Instagram upload", 0.05)
    box = _post(f"{ig}/media", token, media_type="REELS", upload_type="resumable", caption=caption[:2200], share_to_feed="true")
    cid = box["id"]
    upload_url = box.get("uri") or f"https://rupload.facebook.com/ig-api-upload/{API}/{cid}"
    prog("Uploading the video", 0.15)
    _upload(upload_url, token, video)
    prog("Instagram is processing it", 0.6)
    for n in range(120):   # up to ~10 minutes
        st = _get(cid, token, fields="status_code,status")
        code = st.get("status_code")
        if code == "FINISHED":
            break
        if code in ("ERROR", "EXPIRED"):
            raise MetaError(f"Instagram couldn't process the video: {st.get('status') or code}")
        time.sleep(5)
        prog("Instagram is processing it", min(0.9, 0.6 + n * 0.004))
    else:
        raise MetaError("Instagram took longer than 10 minutes to process the video. Try again in a bit.")
    prog("Publishing", 0.95)
    pub = _post(f"{ig}/media_publish", token, creation_id=cid)
    media_id = pub["id"]
    link = ""
    try:
        link = _get(media_id, token, fields="permalink").get("permalink", "")
    except MetaError:
        pass
    return {"platform": "instagram", "media_id": media_id, "url": link}


def publish_facebook(video, caption, when=None, prog=lambda *a: None):
    m = _need("fb")
    token, page = m["page_token"], m["page_id"]
    if not Path(video or "").exists():
        raise MetaError("The video file for this post is missing. Export it again in Studio.")
    prog("Starting the Facebook upload", 0.05)
    start = _post(f"{page}/video_reels", token, upload_phase="start")
    vid = start["video_id"]
    prog("Uploading the video", 0.2)
    _upload(start.get("upload_url") or f"https://rupload.facebook.com/video-upload/{API}/{vid}", token, video)
    prog("Publishing", 0.8)
    extra = {}
    if when and when > time.time() + 15 * 60:
        extra = {"video_state": "SCHEDULED", "scheduled_publish_time": str(int(when))}
    else:
        extra = {"video_state": "PUBLISHED"}
    _post(f"{page}/video_reels", token, upload_phase="finish", video_id=vid, description=caption[:5000], **extra)
    link = f"https://www.facebook.com/reel/{vid}"
    return {"platform": "facebook", "media_id": vid, "url": link, "scheduled": extra["video_state"] == "SCHEDULED"}


IG_METRICS = ["views", "reach", "likes", "comments", "shares", "saved", "ig_reels_avg_watch_time"]


def _ig_insights(media_id, token):
    out = {}
    try:
        rows = _get(f"{media_id}/insights", token, metric=",".join(IG_METRICS)).get("data", [])
    except MetaError:
        rows = []
        for metric in IG_METRICS:   # one bad metric fails the whole call, so fall back one by one
            try:
                rows += _get(f"{media_id}/insights", token, metric=metric).get("data", [])
            except MetaError:
                continue
    for r in rows:
        v = (r.get("values") or [{}])[0].get("value", r.get("total_value", {}).get("value"))
        if isinstance(v, (int, float)):
            out[r["name"]] = v
    return out


def sync(prog=lambda *a: None):
    """Pull followers and recent Reels numbers into Studio."""
    from . import social as S
    m = _need("fb")
    token = m["page_token"]
    res = {"instagram": 0, "facebook_followers": None, "instagram_followers": None, "added": 0, "updated": 0}
    followers = {}
    try:
        page = _get(m["page_id"], token, fields="followers_count,fan_count")
        followers["facebook"] = int(page.get("followers_count") or page.get("fan_count") or 0)
        res["facebook_followers"] = followers["facebook"]
    except MetaError:
        pass
    if m.get("ig_id"):
        prog("Reading Instagram", 0.1)
        acct = _get(m["ig_id"], token, fields="followers_count,username")
        followers["instagram"] = int(acct.get("followers_count") or 0)
        res["instagram_followers"] = followers["instagram"]
        media = _get(f"{m['ig_id']}/media", token, fields="id,caption,media_product_type,media_type,timestamp,permalink,like_count,comments_count",
                     limit=50).get("data", [])
        rows = []
        for n, it in enumerate(media):
            prog("Reading Instagram numbers", 0.15 + 0.8 * n / max(len(media), 1))
            ins = _ig_insights(it["id"], token)
            stats = {"views": int(ins.get("views") or 0), "likes": int(ins.get("likes", it.get("like_count") or 0)),
                     "comments": int(ins.get("comments", it.get("comments_count") or 0)), "shares": int(ins.get("shares") or 0),
                     "saves": int(ins.get("saved") or 0)}
            if ins.get("ig_reels_avg_watch_time"):
                stats["avg_watch_s"] = round(ins["ig_reels_avg_watch_time"] / 1000, 1)
            if not stats["views"]:
                continue
            rows.append({"media_id": it["id"], "url": it.get("permalink", ""), "caption": it.get("caption") or "",
                         "timestamp": it.get("timestamp"), "stats": stats})
            res["instagram"] += 1
        r = S.merge_synced("instagram", rows)
        res["added"] += r["added"]
        res["updated"] += r["updated"]
    if followers:
        S.save_profile({"followers": {**S.profile()["followers"], **followers}})
    m = creds()
    m["last_sync"] = time.time()
    _save(m)
    return res
