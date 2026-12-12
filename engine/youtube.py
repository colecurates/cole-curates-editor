"""YouTube connection: Google OAuth for a Desktop app client (loopback redirect, PKCE), channel numbers, Shorts upload.

Setup: a Google Cloud project with YouTube Data API v3 + YouTube Analytics API, an External consent screen with Cole as
a test user, and an OAuth client of type "Desktop app" whose JSON she loads into Studio. Desktop clients accept any
http://127.0.0.1:<port> redirect, so the random port the app runs on is fine.

Uploads from a project that Google hasn't audited are locked to private (Google's rule, not ours); reading her own
channel's numbers works right away.
"""
import base64, hashlib, json, secrets, time
from datetime import date
from pathlib import Path
from urllib.parse import urlencode

import httpx

AUTH = "https://accounts.google.com/o/oauth2/v2/auth"
TOKEN = "https://oauth2.googleapis.com/token"
DATA = "https://www.googleapis.com/youtube/v3"
UPLOAD = "https://www.googleapis.com/upload/youtube/v3/videos"
ANALYTICS = "https://youtubeanalytics.googleapis.com/v2/reports"
SCOPES = ["https://www.googleapis.com/auth/youtube.upload", "https://www.googleapis.com/auth/youtube.readonly",
          "https://www.googleapis.com/auth/yt-analytics.readonly"]
_PENDING = {}   # state -> {verifier, redirect}


class YTError(RuntimeError):
    pass


def _settings():
    from . import projects as P
    return P.settings()


def creds():
    return _settings().get("youtube") or {}


def _save(y):
    from . import projects as P
    s = P.settings()
    s["youtube"] = y
    P.save_settings(s)


def status():
    y = creds()
    return {"connected": bool(y.get("refresh_token")), "has_client": bool(y.get("client_id") and y.get("client_secret")),
            "channel_title": y.get("channel_title"), "channel_id": y.get("channel_id"), "last_sync": y.get("last_sync"),
            "audited": bool(y.get("audited")), "last_upload_private": y.get("last_upload_private", False)}


def set_client(raw_json=None, client_id=None, client_secret=None):
    """Accept the downloaded client_secret_*.json (Desktop app) or the two values."""
    if raw_json:
        try:
            data = json.loads(raw_json)
        except ValueError:
            raise YTError("That isn't the JSON file Google gave you. Download it again from Clients in Google Cloud.")
        block = data.get("installed") or data.get("web")
        if not block:
            raise YTError("That JSON isn't an OAuth client. Make sure you created an OAuth client ID, not an API key or service account.")
        if "web" in data:
            raise YTError("This client is the 'Web application' type. Create one of type 'Desktop app' instead.")
        client_id, client_secret = block.get("client_id"), block.get("client_secret")
    if not (client_id and client_secret):
        raise YTError("Client ID and client secret are both needed.")
    y = creds()
    y.update({"client_id": client_id.strip(), "client_secret": client_secret.strip()})
    _save(y)
    return status()


def auth_url(redirect):
    y = creds()
    if not y.get("client_id"):
        raise YTError("Load your Google client JSON first.")
    verifier = secrets.token_urlsafe(64)
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b"=").decode()
    state = secrets.token_urlsafe(16)
    _PENDING[state] = {"verifier": verifier, "redirect": redirect, "t": time.time()}
    return AUTH + "?" + urlencode({"client_id": y["client_id"], "redirect_uri": redirect, "response_type": "code",
                                   "scope": " ".join(SCOPES), "access_type": "offline", "prompt": "consent",
                                   "code_challenge": challenge, "code_challenge_method": "S256", "state": state})


def _check(r):
    try:
        data = r.json()
    except ValueError:
        raise YTError(f"Google answered {r.status_code}: {r.text[:200]}")
    if r.status_code >= 400 or (isinstance(data, dict) and data.get("error")):
        e = data.get("error")
        if isinstance(e, dict):
            msg = e.get("message") or str(e)
            reasons = [x.get("reason") for x in e.get("errors", [])]
            if "quotaExceeded" in reasons:
                msg = "YouTube's daily API quota is used up. It resets at midnight Pacific time."
            elif "youtubeSignupRequired" in reasons:
                msg = "This Google account has no YouTube channel. Sign in with the account that owns your channel."
        else:
            msg = data.get("error_description") or str(e)
            if e == "invalid_grant":
                msg = "Google signed you out (test-mode logins expire after 7 days). Click Connect YouTube again."
        raise YTError(msg)
    return data


def finish(code, state):
    p = _PENDING.pop(state, None)
    if not p:
        raise YTError("That sign-in link expired. Click Connect YouTube again.")
    y = creds()
    with httpx.Client(timeout=60) as c:
        tok = _check(c.post(TOKEN, data={"client_id": y["client_id"], "client_secret": y["client_secret"], "code": code,
                                         "code_verifier": p["verifier"], "grant_type": "authorization_code",
                                         "redirect_uri": p["redirect"]}))
    y.update({"access_token": tok["access_token"], "expires": time.time() + int(tok.get("expires_in", 3600)) - 60})
    if tok.get("refresh_token"):
        y["refresh_token"] = tok["refresh_token"]
    _save(y)
    ch = _get(f"{DATA}/channels", part="snippet", mine="true").get("items", [])
    if not ch:
        raise YTError("Signed in, but that Google account has no YouTube channel.")
    y = creds()
    y.update({"channel_id": ch[0]["id"], "channel_title": ch[0]["snippet"]["title"], "connected_at": time.time()})
    _save(y)
    return status()


def disconnect():
    y = creds()
    _save({"client_id": y.get("client_id"), "client_secret": y.get("client_secret")})
    return status()


def _token():
    y = creds()
    if not y.get("refresh_token"):
        raise YTError("Connect YouTube first (Growth → My accounts).")
    if y.get("access_token") and y.get("expires", 0) > time.time():
        return y["access_token"]
    with httpx.Client(timeout=60) as c:
        tok = _check(c.post(TOKEN, data={"client_id": y["client_id"], "client_secret": y["client_secret"],
                                         "refresh_token": y["refresh_token"], "grant_type": "refresh_token"}))
    y.update({"access_token": tok["access_token"], "expires": time.time() + int(tok.get("expires_in", 3600)) - 60})
    _save(y)
    return y["access_token"]


def _get(url, **params):
    with httpx.Client(timeout=60) as c:
        return _check(c.get(url, params=params, headers={"Authorization": f"Bearer {_token()}"}))


def upload(video, title, description, tags=None, prog=lambda *a: None):
    if not Path(video or "").exists():
        raise YTError("The video file for this post is missing. Export it again in Studio.")
    meta = {"snippet": {"title": (title or "New Short")[:100], "description": (description or "")[:5000],
                        "tags": [t.lstrip("#") for t in (tags or [])][:15], "categoryId": "19"},   # 19 = Travel & Events
            "status": {"privacyStatus": "public", "selfDeclaredMadeForKids": False}}
    size = Path(video).stat().st_size
    prog("Starting the YouTube upload", 0.05)
    with httpx.Client(timeout=httpx.Timeout(900, connect=30)) as c:
        r = c.post(UPLOAD, params={"uploadType": "resumable", "part": "snippet,status"}, json=meta,
                   headers={"Authorization": f"Bearer {_token()}", "X-Upload-Content-Type": "video/mp4",
                            "X-Upload-Content-Length": str(size)})
        if r.status_code >= 400:
            _check(r)
        loc = r.headers.get("Location")
        if not loc:
            raise YTError("YouTube didn't return an upload address.")
        prog("Uploading the video", 0.2)
        with open(video, "rb") as f:
            done = _check(c.put(loc, content=f, headers={"Authorization": f"Bearer {_token()}", "Content-Type": "video/mp4",
                                                          "Content-Length": str(size)}))
    vid = done["id"]
    privacy = (done.get("status") or {}).get("privacyStatus", "public")
    y = creds()
    y["last_upload_private"] = privacy != "public"
    _save(y)
    return {"platform": "youtube", "media_id": vid, "url": f"https://youtube.com/shorts/{vid}", "privacy": privacy}


def sync(prog=lambda *a: None):
    from . import social as S
    y = creds()
    prog("Reading your channel", 0.1)
    ch = _get(f"{DATA}/channels", part="statistics,contentDetails", mine="true")["items"][0]
    subs = int(ch["statistics"].get("subscriberCount") or 0)
    uploads = ch["contentDetails"]["relatedPlaylists"]["uploads"]
    items = _get(f"{DATA}/playlistItems", part="contentDetails", playlistId=uploads, maxResults=50).get("items", [])
    ids = [i["contentDetails"]["videoId"] for i in items]
    rows = []
    if ids:
        prog("Reading video numbers", 0.4)
        vids = _get(f"{DATA}/videos", part="snippet,statistics,contentDetails", id=",".join(ids)).get("items", [])
        extra = {}
        try:   # shares and % watched only come from the Analytics API
            rep = _get(ANALYTICS, ids="channel==MINE", startDate="2015-01-01", endDate=date.today().isoformat(),
                       metrics="views,shares,averageViewPercentage,subscribersGained", dimensions="video",
                       filters="video==" + ",".join(ids), maxResults=50)
            cols = [h["name"] for h in rep.get("columnHeaders", [])]
            for row in rep.get("rows", []):
                d = dict(zip(cols, row))
                extra[d["video"]] = d
        except YTError:
            pass
        for v in vids:
            st = v.get("statistics", {})
            ex = extra.get(v["id"], {})
            stats = {"views": int(st.get("viewCount") or 0), "likes": int(st.get("likeCount") or 0),
                     "comments": int(st.get("commentCount") or 0), "shares": int(ex.get("shares") or 0)}
            if ex.get("averageViewPercentage") is not None:
                stats["watch_pct"] = round(float(ex["averageViewPercentage"]), 1)
            if ex.get("subscribersGained") is not None:
                stats["follows"] = int(ex["subscribersGained"])
            rows.append({"media_id": v["id"], "url": f"https://youtube.com/shorts/{v['id']}",
                         "caption": v["snippet"].get("title", ""), "timestamp": v["snippet"].get("publishedAt"), "stats": stats})
    r = S.merge_synced("youtube", rows)
    S.save_profile({"followers": {**S.profile()["followers"], "youtube": subs}})
    y = creds()
    y["last_sync"] = time.time()
    _save(y)
    return {"videos": len(rows), "subscribers": subs, **r}
