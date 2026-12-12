"""Social media manager: the part of Studio that runs Cole's channels day to day.

Idea -> film -> edit (Studio) -> post everywhere -> log numbers -> learn what grows -> pitch brands.

Everything lives in ~/Movies/Cole Curates Studio/social/ as plain JSON:
- profile.json  handles, follower counts (with history), posting goal, content pillars, media-kit facts, brand pitches
- ideas.json    the idea bank (idea -> filming -> editing -> posted)
- posts.json    every post: the video, one caption per platform, schedule, links once posted, numbers per platform

Posting today is "assisted": Studio writes each platform's caption, copies it, shows the video in Finder and
opens that platform's upload page, then you paste the live link back. Direct API posting needs each platform to
approve a developer app first (see PLATFORMS[...]["api"]); until then nothing here pretends to post for you.
"""
import csv, io, json, re, statistics, time, uuid
from datetime import datetime, timedelta
from pathlib import Path
from typing import List, Optional

from pydantic import BaseModel

from .config import DATA_DIR, EXPORTS_DIR

SOCIAL_DIR = DATA_DIR / "social"
MEDIAKIT_DIR = DATA_DIR / "mediakit"

PLATFORMS = {
    "tiktok": {"label": "TikTok", "upload": "https://www.tiktok.com/tiktokstudio/upload",
               "api": "TikTok Content Posting API. Posts stay private (only you can see them) until TikTok audits the app."},
    "instagram": {"label": "Instagram", "upload": "https://business.facebook.com/latest/reels_composer",
                  "api": "Meta Graph API. Works for your own Business or Creator account while the app stays in development mode "
                         "(you as the app's admin), so this is the first one to wire up."},
    "facebook": {"label": "Facebook", "upload": "https://business.facebook.com/latest/reels_composer",
                 "api": "Meta Graph API, same app as Instagram, posts to your Facebook Page."},
    "youtube": {"label": "YouTube Shorts", "upload": "https://studio.youtube.com/channel/UC/videos/upload?d=ud",
                "api": "YouTube Data API. Uploads from an unaudited app are locked to private until Google approves an audit."},
    "pinterest": {"label": "Pinterest", "upload": "https://www.pinterest.com/pin-creation-tool/",
                  "api": "Pinterest API v5. Trial access first, then apply for Standard access to publish publicly."},
}
ORDER = list(PLATFORMS)
STAGES = ["idea", "filming", "editing", "posted"]
METRICS = ["views", "likes", "comments", "shares", "saves", "follows", "watch_pct"]

DEFAULT_PROFILE = {
    "name": "Cole Curates", "tagline": "Whimsical, tropical travel and events, planned for you.",
    "handles": {p: "" for p in ORDER}, "followers": {p: 0 for p in ORDER}, "follower_log": [],
    "goal_per_week": 5, "platforms_on": ["tiktok", "instagram", "youtube", "facebook", "pinterest"],
    "pillars": ["budget travel hacks", "dreamy places", "trip planning tips", "events and celebrations", "day in my life"],
    "website": "", "email": "", "location": "", "audience": "", "past_brands": "", "rates": "", "services": "",
    "pitches": [], "tiktok_via": "metricool",
}
METRICOOL_PLANNER = "https://app.metricool.com/planner"


# ---------------------------------------------------------------- storage
def _f(name):
    return SOCIAL_DIR / f"{name}.json"


def _read(name, default):
    f = _f(name)
    if not f.exists():
        return json.loads(json.dumps(default))
    try:
        return json.loads(f.read_text())
    except json.JSONDecodeError:
        f.rename(f.with_suffix(f".broken-{int(time.time())}.json"))
        return json.loads(json.dumps(default))


def _write(name, data):
    SOCIAL_DIR.mkdir(parents=True, exist_ok=True)
    tmp = _f(name).with_suffix(".tmp")
    tmp.write_text(json.dumps(data, indent=1))
    tmp.replace(_f(name))


def _id():
    return uuid.uuid4().hex[:10]


def profile():
    p = {**DEFAULT_PROFILE, **_read("profile", {})}
    p["handles"] = {**DEFAULT_PROFILE["handles"], **p.get("handles", {})}
    p["followers"] = {**DEFAULT_PROFILE["followers"], **p.get("followers", {})}
    return p


def save_profile(patch):
    p = profile()
    old = dict(p["followers"])
    for k, v in patch.items():
        if k in DEFAULT_PROFILE:
            p[k] = v
    today = datetime.now().strftime("%Y-%m-%d")
    for plat, n in p["followers"].items():
        try:
            n = int(n or 0)
        except (TypeError, ValueError):
            n = 0
        p["followers"][plat] = n
        if n and n != int(old.get(plat) or 0):
            p["follower_log"] = [e for e in p["follower_log"] if not (e["date"] == today and e["platform"] == plat)]
            p["follower_log"].append({"date": today, "platform": plat, "n": n})
    p["followers_updated"] = time.time() if p["followers"] != old else p.get("followers_updated")
    _write("profile", p)
    return p


# ---------------------------------------------------------------- ideas
def ideas():
    return _read("ideas", [])


def add_idea(data):
    lst = ideas()
    idea = {"id": _id(), "title": data.get("title", "").strip() or "Untitled idea", "hook": data.get("hook", ""),
            "pillar": data.get("pillar", ""), "notes": data.get("notes", ""), "stage": data.get("stage", "idea"),
            "why": data.get("why", ""), "source": data.get("source", "me"), "created": time.time(), "updated": time.time()}
    lst.insert(0, idea)
    _write("ideas", lst)
    return idea


def update_idea(iid, patch):
    lst = ideas()
    for i in lst:
        if i["id"] == iid:
            i.update({k: v for k, v in patch.items() if k in ("title", "hook", "pillar", "notes", "stage", "project_id")})
            i["updated"] = time.time()
            _write("ideas", lst)
            return i
    raise KeyError(iid)


def delete_idea(iid):
    _write("ideas", [i for i in ideas() if i["id"] != iid])


class IdeaOut(BaseModel):
    title: str
    hook: str
    pillar: str
    why: str


class IdeaBatch(BaseModel):
    ideas: List[IdeaOut]


IDEA_SYSTEM = """You plan short-form videos (TikTok, Reels, Shorts) for Cole Curates, a travel and event planning creator
whose look is whimsical and tropical. Cole's goal is to grow an audience she can turn into planning clients and brand deals.
Write video ideas she can film on a phone, alone, in under 20 minutes each.
For each idea:
- title: what the video is, in a few plain words.
- hook: the exact first line she says on camera (max 12 words). It must open a loop or promise a payoff in the first
  2 seconds: a surprising number, a mistake, a POV, a "this cost me", a before/after. No clickbait she can't pay off.
- pillar: one of her content pillars.
- why: one sentence on why this should work, pointing at her own numbers when they are given.
Lean toward what her numbers say is working, but keep about one in four ideas as a test of something new.
Never repeat an idea that is already in her bank."""

STARTER_IDEAS = [
    ("3 apps that planned my whole trip for free", "I planned this entire trip without paying a planner. here's how.", "trip planning tips"),
    ("What $100 a day gets you in {place}", "this is what $100 a day actually gets you here", "budget travel hacks"),
    ("POV: you let a planner do the boring part", "pov: you finally stopped planning trips at 2am", "trip planning tips"),
    ("The mistake that almost ruined my trip", "I almost lost my whole trip because of one checkbox", "budget travel hacks"),
    ("A dreamy spot nobody posts", "nobody talks about this place and I get why now", "dreamy places"),
    ("Planning a birthday trip in 60 seconds", "watch me plan a full birthday trip in one minute", "events and celebrations"),
    ("Pack with me: carry-on only", "I fit two weeks into a carry-on. here's the trick.", "day in my life"),
]


def generate_ideas(api_key: Optional[str], count=7, prog=lambda *a: None):
    bank = ideas()
    prof = profile()
    if api_key:
        from . import ai
        prog("Reading what's working", 0.2)
        ins = insights()
        have = "\n".join(f"- {i['title']}" for i in bank[:60]) or "(empty)"
        wins = "\n".join(f"- {t['title']} ({t['views']:,} views, {t['platform']})" for t in ins.get("top", [])[:5]) or "(no numbers yet)"
        tips = "\n".join(f"- {c['text']}" for c in ins.get("cards", [])[:6]) or "(none yet)"
        content = (f"Content pillars: {', '.join(prof['pillars'])}\nAudience: {prof.get('audience') or 'not written yet'}\n"
                   f"Top posts so far:\n{wins}\nWhat the numbers say:\n{tips}\nAlready in the idea bank:\n{have}\n\n"
                   f"Write {count} new ideas.")
        prog("Writing ideas", 0.5)
        out = ai._parse(ai._client(api_key), ai._with_brand(IDEA_SYSTEM), content, IdeaBatch, effort="medium")
        new = [add_idea({**i.model_dump(), "source": "claude"}) for i in out.ideas[:count]]
        return {"ideas": new, "source": "claude"}
    have = {i["title"].lower() for i in bank}
    place = (prof.get("location") or "Mexico").split(",")[0]
    new = []
    for t, h, p in STARTER_IDEAS:
        t = t.format(place=place)
        if t.lower() not in have:
            new.append(add_idea({"title": t, "hook": h, "pillar": p, "source": "template",
                                 "why": "A proven short-form format: a clear promise in the first line and a payoff by the end."}))
        if len(new) >= count:
            break
    return {"ideas": new, "source": "template"}


# ---------------------------------------------------------------- posts
def posts():
    return _read("posts", [])


def _save_post(post):
    lst = posts()
    for n, p in enumerate(lst):
        if p["id"] == post["id"]:
            lst[n] = post
            break
    else:
        lst.insert(0, post)
    _write("posts", lst)
    return post


def get_post(pid):
    for p in posts():
        if p["id"] == pid:
            return p
    raise KeyError(pid)


def _tag(t):
    t = "#" + re.sub(r"[^\w]", "", str(t).lower().lstrip("#"))
    return t if len(t) > 1 else ""


def _clean_tags(tags, n):
    out = []
    for t in tags:
        t = _tag(t)
        if t and t not in out:
            out.append(t)
    return out[:n]


def _tidy(d):
    for v in d.values():
        for k in ("caption", "title"):
            if k in v:
                v[k] = re.sub(r"\n{3,}", "\n\n", v[k]).strip()
    return d


def platform_copy(kit, title, prof):
    """Turn one post kit into each platform's own shape (template version; Claude can rewrite it)."""
    return _tidy(_platform_copy(kit, title, prof))


def _platform_copy(kit, title, prof):
    cap = (kit.get("caption") or title).strip()
    tags = kit.get("hashtags") or ["#traveltok"]
    q = (kit.get("comment_prompt") or "").strip()
    words = " ".join(t.lstrip("#") for t in tags)
    first = re.split(r"(?<=[.!?])\s", cap)[0][:95]
    link = prof.get("website", "")
    return {
        "tiktok": {"caption": f"{cap}\n\n{' '.join(_clean_tags(tags, 5))}"},
        "instagram": {"caption": f"{cap}\n\n{q}\n\n{' '.join(_clean_tags(tags, 5))}".replace("\n\n\n\n", "\n\n")},
        "facebook": {"caption": f"{cap}\n\n{q}".strip() + "\n\n" + " ".join(_clean_tags(tags, 2))},
        "youtube": {"title": f"{first.rstrip('.')} #shorts"[:100],
                    "caption": f"{cap}\n\n{q}\n\n{' '.join(_clean_tags(tags, 3))} #shorts".strip()},
        "pinterest": {"title": first[:100], "link": link,
                      "caption": f"{cap} Ideas for {words}. Save this for your next trip."[:500]},
    }


class PlatformText(BaseModel):
    platform: str
    title: str
    caption: str
    hashtags: List[str]


class PlatformSet(BaseModel):
    posts: List[PlatformText]


COPY_SYSTEM = """You write the post text for one short travel/lifestyle video by Cole Curates for every platform she posts to.
Cole's voice: warm, a little playful, lowercase-friendly, no corporate words, no ALL CAPS, at most one emoji per caption.
Only say what the hook and transcript support. Never promise DMs, links in bio or freebies unless the transcript does.
Per platform:
- tiktok: caption up to 150 characters, first words are a hook or a question that makes people comment. 3-5 hashtags
  (one broad, the rest specific: place, topic). title "".
- instagram: caption up to 300 characters: hook line, one line of value, then a question for the comments. Exactly 3-5
  hashtags (Instagram caps posts at 5). title "".
- facebook: 1-2 friendly sentences plus a question. 0-2 hashtags. title "".
- youtube: title up to 70 characters that makes the payoff clear and searchable (put the place or topic words in it).
  caption 1-2 sentences with search words. 3 hashtags, one of them #shorts.
- pinterest: title up to 100 characters written like a search ("Tulum on a budget: 3 free beaches"). caption up to
  400 characters, keyword-rich and helpful, no hashtags (Pinterest search reads the words, not tags). hashtags [].
Return one entry per platform asked for."""


def ai_copy(api_key, title, kit, transcript, platforms):
    from . import ai
    content = (f"Platforms: {', '.join(platforms)}\nVideo: {title}\nHook on screen: {kit.get('hook', '')}\n"
               f"Starting caption: {kit.get('caption', '')}\nTranscript:\n{(transcript or '')[:6000]}")
    out = ai._parse(ai._client(api_key), ai._with_brand(COPY_SYSTEM), content, PlatformSet, effort="medium")
    res = {}
    for p in out.posts:
        key = p.platform.lower().replace(" shorts", "").strip()
        if key not in PLATFORMS:
            continue
        n = {"instagram": 5, "tiktok": 5, "facebook": 2, "youtube": 3, "pinterest": 0}[key]
        tags = " ".join(_clean_tags(p.hashtags, n))
        entry = {"caption": (p.caption.strip() + ("\n\n" + tags if tags else "")).strip()}
        if key in ("youtube", "pinterest"):
            entry["title"] = p.title.strip()[:100]
        res[key] = entry
    return res


def _transcript(project):
    byid = {s["id"]: s for s in project.get("sentences", [])}
    return " ".join(byid[i]["text"] for i in project.get("order", []) if i in byid and byid[i].get("keep"))


def new_post(data, api_key=None, project=None):
    prof = profile()
    plats = data.get("platforms") or prof["platforms_on"]
    title = data.get("title") or (project or {}).get("name") or "New post"
    kit = (project or {}).get("postkit") or {}
    hook = re.sub(r"\*", "", ((project or {}).get("hook") or {}).get("text", "") or "")
    kit = {**kit, "hook": hook, "caption": kit.get("caption") or hook or title}
    copy = platform_copy(kit, title, prof)
    source = "template"
    if api_key and project:
        try:
            copy.update(ai_copy(api_key, title, kit, _transcript(project), plats))
            source = "claude"
        except Exception as e:
            source = f"template ({type(e).__name__})"
    video = data.get("video") or ""
    ex = next((e for e in reversed((project or {}).get("exports", [])) if e.get("path") == video), None) if project else None
    if project and not ex and project.get("exports"):
        ex = project["exports"][-1]
        video = ex["path"]
    post = {"id": _id(), "title": title, "project_id": (project or {}).get("id"), "idea_id": data.get("idea_id"),
            "video": video, "cover": (ex or {}).get("cover"), "duration": (ex or {}).get("duration") or (project or {}).get("duration"),
            "pillar": data.get("pillar", ""), "hook": hook or data.get("hook", ""),
            "when": data.get("when"), "created": time.time(), "copy_source": source,
            "platforms": {p: {**copy.get(p, {"caption": kit["caption"]}), "status": "draft", "url": "", "posted_at": None}
                          for p in plats},
            "stats": {}}
    if data.get("idea_id"):
        try:
            update_idea(data["idea_id"], {"stage": "editing", "project_id": post["project_id"]})
        except KeyError:
            pass
    return _save_post(post)


def update_post(pid, patch):
    post = get_post(pid)
    for k in ("title", "when", "pillar", "hook", "video"):
        if k in patch:
            post[k] = patch[k]
    for plat, v in (patch.get("platforms") or {}).items():
        if v is None:
            post["platforms"].pop(plat, None)
            continue
        cur = post["platforms"].setdefault(plat, {"caption": "", "status": "draft", "url": "", "posted_at": None})
        cur.update(v)
        if v.get("status") == "posted" and not cur.get("posted_at"):
            cur["posted_at"] = time.time()
        if v.get("status") in ("draft", "scheduled", "publishing"):
            cur["posted_at"] = None
    if all(p.get("status") == "posted" for p in post["platforms"].values()) and post.get("idea_id"):
        try:
            update_idea(post["idea_id"], {"stage": "posted"})
        except KeyError:
            pass
    return _save_post(post)


def delete_post(pid):
    _write("posts", [p for p in posts() if p["id"] != pid])


def log_stats(pid, platform, numbers):
    post = get_post(pid)
    row = {}
    for m in METRICS:
        v = numbers.get(m)
        if v in (None, ""):
            continue
        try:
            row[m] = float(v) if m == "watch_pct" else int(float(str(v).replace(",", "")))
        except ValueError:
            pass
    row["logged_at"] = time.time()
    post.setdefault("stats", {})[platform] = row
    return _save_post(post)


# ---------------------------------------------------------------- CSV import
COLS = {
    "views": ["video views", "views", "plays", "impressions", "reach", "video_views", "total play", "view count", "viewcount"],
    "likes": ["likes", "reactions", "like"],
    "comments": ["comments", "comment"],
    "shares": ["shares", "share"],
    "saves": ["saves", "saved", "save", "favorites", "bookmarks"],
    "follows": ["follows", "new followers", "subscribers gained", "subscribers", "followers gained"],
    "watch_pct": ["average percentage viewed", "watched full video", "completion rate", "avg. percentage viewed"],
    "title": ["video title", "title", "description", "caption", "post", "content", "pin title", "text", "post text"],
    "date": ["post time", "publish time", "date", "published", "video publish time", "created", "time"],
    "url": ["permalink", "link", "url", "video link"],
}


def _match(header):
    h = header.strip().lower()
    for key, names in COLS.items():
        if h in names:
            return key
    for key, names in COLS.items():
        if any(n in h for n in names):
            return key
    return None


def _num(v):
    v = str(v or "").strip().replace(",", "").replace("%", "")
    mult = 1
    if v[-1:].lower() == "k":
        mult, v = 1000, v[:-1]
    elif v[-1:].lower() == "m":
        mult, v = 1_000_000, v[:-1]
    try:
        return float(v) * mult
    except ValueError:
        return None


def _date(v):
    v = str(v or "").strip()
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M:%S", "%Y-%m-%d %H:%M", "%Y-%m-%d", "%m/%d/%Y %H:%M", "%m/%d/%Y",
                "%b %d, %Y", "%d %b %Y", "%B %d, %Y"):
        for cand in (v, v[:19], v[:16], v[:10]):
            try:
                return datetime.strptime(cand.strip(), fmt).timestamp()
            except ValueError:
                continue
    m = re.match(r"(\d{4}-\d{2}-\d{2})", v)
    return datetime.strptime(m.group(1), "%Y-%m-%d").timestamp() if m else None


def import_csv(text, platform):
    """Analytics exports from TikTok Studio, Meta Business Suite, YouTube Studio and Pinterest. Columns are matched by name."""
    if platform not in PLATFORMS:
        raise ValueError("Pick which platform this file is from.")
    text = text.lstrip("﻿")
    lines = text.splitlines()
    # some exports put a title line or two above the real header
    start = next((n for n, l in enumerate(lines[:10]) if sum(_match(c) is not None for c in next(csv.reader([l]), [])) >= 2), 0)
    reader = csv.DictReader(io.StringIO("\n".join(lines[start:])))
    mapping = {h: _match(h) for h in (reader.fieldnames or [])}
    if not any(v == "views" for v in mapping.values()):
        raise ValueError("Couldn't find a views column in that file. Export the per-post (content) report, not the overview.")
    lst = posts()
    by_url = {p["platforms"].get(platform, {}).get("url"): p for p in lst if p["platforms"].get(platform, {}).get("url")}
    added = updated = 0
    for row in reader:
        rec = {}
        for h, key in mapping.items():
            if key and key not in rec and row.get(h) not in (None, ""):
                rec[key] = row[h]
        if _num(rec.get("views")) is None:
            continue
        nums = {m: _num(rec.get(m)) for m in METRICS if _num(rec.get(m)) is not None}
        if "watch_pct" in nums and nums["watch_pct"] <= 1:
            nums["watch_pct"] *= 100
        stats = {m: (round(v, 1) if m == "watch_pct" else int(v)) for m, v in nums.items()}
        stats["logged_at"] = time.time()
        url = (rec.get("url") or "").strip()
        title = re.sub(r"\s+", " ", rec.get("title") or "").strip()[:120] or f"{PLATFORMS[platform]['label']} post"
        when = _date(rec.get("date"))
        post = by_url.get(url) if url else None
        if not post:
            post = next((p for p in lst if p.get("source") == "import" and p["title"] == title
                         and (p.get("when_posted") or 0) == (when or 0) and platform in p["platforms"]), None)
        if post:
            post.setdefault("stats", {})[platform] = stats
            updated += 1
            continue
        lst.append({"id": _id(), "title": title, "source": "import", "video": "", "cover": None, "pillar": guess_pillar(title),
                    "hook": title, "when": None, "when_posted": when, "created": time.time(), "duration": None,
                    "platforms": {platform: {"caption": title, "status": "posted", "url": url, "posted_at": when}},
                    "stats": {platform: stats}})
        added += 1
    _write("posts", lst)
    return {"added": added, "updated": updated, "columns": {h: k for h, k in mapping.items() if k}}


def guess_pillar(text):
    t = (text or "").lower()
    rules = [("budget travel hacks", r"budget|cheap|free|\$|save|hack|cost"), ("events and celebrations", r"wedding|birthday|party|event|bach"),
             ("trip planning tips", r"plan|itinerary|book|tip|app|how to"), ("day in my life", r"day in|pack|vlog|morning|grwm"),
             ("dreamy places", r"beach|island|hotel|resort|view|sunset|hidden")]
    pillars = profile()["pillars"]
    for name, pat in rules:
        if name in pillars and re.search(pat, t):
            return name
    return ""


# ---------------------------------------------------------------- insights
def _rows():
    """One row per (post, platform) that has numbers."""
    out = []
    for p in posts():
        for plat, s in (p.get("stats") or {}).items():
            v = s.get("views") or 0
            if v <= 0:
                continue
            posted = (p["platforms"].get(plat) or {}).get("posted_at") or p.get("when_posted") or p.get("created")
            eng = sum(s.get(k, 0) for k in ("likes", "comments", "shares", "saves"))
            out.append({"id": p["id"], "title": p["title"], "platform": plat, "pillar": p.get("pillar") or "",
                        "views": v, "eng": eng / v, "keep": (s.get("saves", 0) + s.get("shares", 0)) / v,
                        "follows": s.get("follows"), "watch": s.get("watch_pct"), "posted": posted,
                        "duration": p.get("duration")})
    return out


def _med(xs):
    return statistics.median(xs) if xs else 0


def _pct(x):
    return f"{x * 100:.1f}%"


def insights():
    rows = _rows()
    prof = profile()
    cards = []
    n = len(rows)
    res = {"rows": n, "cards": cards, "top": [], "platforms": [], "pillars": [], "weekdays": [], "followers": [], "totals": {}}
    if n:
        res["totals"] = {"views": int(sum(r["views"] for r in rows)), "posts": len({r["id"] for r in rows}),
                         "median_views": int(_med([r["views"] for r in rows])), "engagement": round(_med([r["eng"] for r in rows]), 4),
                         "save_share": round(_med([r["keep"] for r in rows]), 4)}
        res["top"] = [{"title": r["title"], "platform": r["platform"], "views": int(r["views"]), "eng": round(r["eng"], 4), "id": r["id"]}
                      for r in sorted(rows, key=lambda r: -r["views"])[:5]]
        med_all = _med([r["views"] for r in rows])
        sure = "" if n >= 15 else f" (from only {n} posts, so treat it as a hint, not a rule)"

        def group(key):
            g = {}
            for r in rows:
                if r[key]:
                    g.setdefault(r[key], []).append(r)
            return {k: v for k, v in g.items()}

        for plat, rs in group("platform").items():
            res["platforms"].append({"platform": plat, "posts": len(rs), "median_views": int(_med([r["views"] for r in rs])),
                                     "engagement": round(_med([r["eng"] for r in rs]), 4)})
        res["platforms"].sort(key=lambda x: -x["median_views"])
        pil = group("pillar")
        for k, rs in pil.items():
            res["pillars"].append({"pillar": k, "posts": len(rs), "median_views": int(_med([r["views"] for r in rs])),
                                   "save_share": round(_med([r["keep"] for r in rs]), 4)})
        res["pillars"].sort(key=lambda x: -x["median_views"])
        ranked = [p for p in res["pillars"] if p["posts"] >= 2]
        if len(ranked) >= 2 and ranked[0]["median_views"] > 1.3 * max(ranked[-1]["median_views"], 1):
            a, b = ranked[0], ranked[-1]
            cards.append({"kind": "do_more", "text": f"\"{a['pillar']}\" videos get {a['median_views']:,} views on a typical post, "
                          f"{a['median_views'] / max(b['median_views'], 1):.1f}x more than \"{b['pillar']}\". Film two more this week{sure}."})
        by_keep = sorted([p for p in res["pillars"] if p["posts"] >= 2], key=lambda x: -x["save_share"])
        if by_keep and (not ranked or by_keep[0]["pillar"] != ranked[0]["pillar"]):
            cards.append({"kind": "saves", "text": f"\"{by_keep[0]['pillar']}\" gets saved and shared the most "
                          f"({_pct(by_keep[0]['save_share'])} of viewers). Saves are what the algorithm pushes to new people, "
                          f"and they're the posts to show brands."})
        days = {}
        for r in rows:
            if r["posted"]:
                days.setdefault(datetime.fromtimestamp(r["posted"]).strftime("%A"), []).append(r["views"])
        res["weekdays"] = sorted([{"day": d, "posts": len(v), "median_views": int(_med(v))} for d, v in days.items()],
                                 key=lambda x: -x["median_views"])
        good_days = [d for d in res["weekdays"] if d["posts"] >= 2]
        if len(good_days) >= 3:
            cards.append({"kind": "timing", "text": f"Your {good_days[0]['day']} posts do best ({good_days[0]['median_views']:,} median views). "
                          f"Schedule your strongest video of the week for {good_days[0]['day']}{sure}."})
        if len(res["platforms"]) >= 2:
            a, b = res["platforms"][0], res["platforms"][-1]
            if a["median_views"] > 2 * max(b["median_views"], 1):
                cards.append({"kind": "platform", "text": f"{PLATFORMS[a['platform']]['label']} is your growth engine right now "
                              f"({a['median_views']:,} median views vs {b['median_views']:,} on {PLATFORMS[b['platform']]['label']}). "
                              f"Post there first, then send the same video everywhere else."})
        short = [r for r in rows if r["duration"] and r["duration"] < 30]
        longer = [r for r in rows if r["duration"] and r["duration"] >= 30]
        if len(short) >= 2 and len(longer) >= 2:
            s, l = _med([r["views"] for r in short]), _med([r["views"] for r in longer])
            better = "under 30 seconds" if s > l else "30 seconds or longer"
            cards.append({"kind": "length", "text": f"Videos {better} get more views for you ({int(max(s, l)):,} vs {int(min(s, l)):,})."})
        watch = [r for r in rows if r["watch"]]
        if len(watch) >= 3:
            low = sorted(watch, key=lambda r: r["watch"])[0]
            cards.append({"kind": "hook", "text": f"\"{low['title'][:50]}\" kept only {low['watch']:.0f}% of viewers. Run it through the "
                          f"Hook lab and see if a stronger first line would have held them."})
        flop = [r for r in rows if r["views"] < 0.4 * med_all]
        if flop and n >= 6:
            cards.append({"kind": "repost", "text": f"{len(flop)} posts got under half your usual views. A flop is usually the hook, not the "
                          f"idea: re-film the best one with a new first line and post it again."})
    # followers
    log = sorted(prof.get("follower_log", []), key=lambda e: e["date"])
    for plat in ORDER:
        pts = [e for e in log if e["platform"] == plat]
        if pts:
            res["followers"].append({"platform": plat, "points": pts[-30:], "now": pts[-1]["n"],
                                     "change_30d": pts[-1]["n"] - next((e["n"] for e in pts if e["date"] >= (datetime.now() - timedelta(days=30)).strftime("%Y-%m-%d")), pts[0]["n"])})
    week = _this_week_count()
    goal = int(prof.get("goal_per_week") or 5)
    if week < goal:
        cards.append({"kind": "consistency", "text": f"You've posted {week} of {goal} videos this week. Consistency beats perfect: "
                      f"one more simple post today counts."})
    if not rows:
        cards.append({"kind": "start", "text": "No numbers yet. Import a CSV from TikTok Studio or Meta Business Suite, or log your last "
                      "5 posts by hand, and this page starts telling you what to make more of."})
    return res


def _week_start():
    d = datetime.now()
    return (d - timedelta(days=d.weekday())).replace(hour=0, minute=0, second=0, microsecond=0).timestamp()


def _this_week_count():
    ws = _week_start()
    return sum(1 for p in posts() if any((x.get("posted_at") or 0) >= ws for x in p["platforms"].values()))


class CoachOut(BaseModel):
    headline: str
    actions: List[str]
    keep_doing: str
    stop_doing: str


COACH_SYSTEM = """You are Cole Curates' growth strategist. She is a travel and event planning creator who needs her channels to
make money: planning clients and brand deals. You get her numbers. Be direct and specific, like a mentor who wants her to win.
- headline: the single most important thing her numbers say, in one sentence.
- actions: exactly 3 things to do this week, each one concrete (what to film or change, how many, on which platform), tied to a number.
- keep_doing / stop_doing: one sentence each.
If the data is thin, say so and make the actions about getting signal fast (posting consistently, testing two hooks)."""


def coach(api_key):
    from . import ai
    ins = insights()
    prof = profile()
    data = json.dumps({k: ins[k] for k in ("totals", "top", "platforms", "pillars", "weekdays", "followers")}, default=str)[:12000]
    content = (f"Goal: {prof.get('goal_per_week')} posts a week. Pillars: {', '.join(prof['pillars'])}.\n"
               f"Followers now: {json.dumps(prof['followers'])}\nNumbers:\n{data}\n"
               f"Rule-based notes already shown to her:\n" + "\n".join(c["text"] for c in ins["cards"]))
    out = ai._parse(ai._client(api_key), ai._with_brand(COACH_SYSTEM), content, CoachOut, effort="high")
    res = {**out.model_dump(), "time": time.time()}
    _write("profile", {**profile(), "last_coach": res})
    return res


# ---------------------------------------------------------------- today
def _exports_not_queued():
    from . import projects as P
    queued = {p.get("video") for p in posts()}
    out = []
    for s in P.list_projects()[:40]:
        try:
            pr = P.load(s["id"])
        except Exception:
            continue
        ex = (pr.get("exports") or [])[-1:] or []
        for e in ex:
            if e.get("path") not in queued and Path(e["path"]).exists() and time.time() - e.get("time", 0) < 21 * 86400:
                out.append({"project_id": pr["id"], "name": pr["name"], "video": e["path"]})
    return out


def today():
    prof = profile()
    now = time.time()
    end_today = datetime.now().replace(hour=23, minute=59, second=59).timestamp()
    tasks = []
    lst = posts()
    for p in lst:
        due = [k for k, v in p["platforms"].items() if v.get("status") != "posted"]
        if not due or p.get("source") == "import":
            continue
        when = p.get("when")
        if when and when <= end_today:
            late = when < now - 3600
            tasks.append({"kind": "post", "id": f"post-{p['id']}", "ref": p["id"], "urgent": True,
                          "title": f"Post \"{p['title']}\"", "detail": ("Was due " if late else "Due ") +
                          datetime.fromtimestamp(when).strftime("%-I:%M %p") + " on " + ", ".join(PLATFORMS[k]["label"] for k in due)})
    for p in lst:
        for k, v in p["platforms"].items():
            pa = v.get("posted_at")
            if v.get("status") == "posted" and pa and now - pa > 44 * 3600 and now - pa < 14 * 86400 and k not in (p.get("stats") or {}):
                tasks.append({"kind": "stats", "id": f"stats-{p['id']}-{k}", "ref": p["id"], "platform": k,
                              "title": f"Log numbers for \"{p['title']}\" on {PLATFORMS[k]['label']}",
                              "detail": "Two days in is when you can tell if it's moving. Takes a minute."})
    for e in _exports_not_queued()[:3]:
        tasks.append({"kind": "queue", "id": f"queue-{e['video']}", "ref": e["project_id"], "video": e["video"],
                      "title": f"Queue \"{e['name']}\" for posting", "detail": "It's edited. Studio will write the caption for every platform."})
    bank = ideas()
    filming = [i for i in bank if i["stage"] == "filming"]
    for i in filming[:2]:
        tasks.append({"kind": "film", "id": f"film-{i['id']}", "ref": i["id"], "title": f"Film \"{i['title']}\"",
                      "detail": f"Open with: {i['hook']}" if i.get("hook") else "Hook first, then the payoff."})
    if not filming:
        pick = next((i for i in bank if i["stage"] == "idea"), None)
        if pick:
            tasks.append({"kind": "film", "id": f"film-{pick['id']}", "ref": pick["id"], "title": f"Pick today's video: \"{pick['title']}\"",
                          "detail": "Nothing is on the filming list. Move this one to filming, or choose another from your bank."})
    if len([i for i in bank if i["stage"] == "idea"]) < 5:
        tasks.append({"kind": "ideas", "id": "ideas", "title": "Top up your idea bank",
                      "detail": "Fewer than 5 ideas waiting. Hit \"Get ideas\" so you never sit down to a blank page."})
    upd = prof.get("followers_updated") or 0
    if now - upd > 7 * 86400:
        tasks.append({"kind": "followers", "id": "followers", "title": "Update your follower counts",
                      "detail": "Once a week. This is the growth line on the Growth page and the numbers in your media kit."})
    today_s = datetime.now().strftime("%Y-%m-%d")
    for n, pt in enumerate(prof.get("pitches", [])):
        if pt.get("follow_up") and pt["follow_up"] <= today_s and pt.get("status") not in ("booked", "passed"):
            tasks.append({"kind": "pitch", "id": f"pitch-{n}", "ref": n, "title": f"Follow up with {pt.get('brand', 'a brand')}",
                          "detail": f"Status: {pt.get('status', 'pitched')}. A short, friendly nudge with one new number."})
    done = _read("done", {})
    done = {k: v for k, v in done.items() if v == today_s}
    for t in tasks:
        t["done"] = t["id"] in done
    ins = insights()
    tip = next((c for c in ins["cards"] if c["kind"] not in ("start", "consistency")), None) or (ins["cards"][0] if ins["cards"] else None)
    upcoming = sorted([{"id": p["id"], "title": p["title"], "when": p["when"],
                        "platforms": [k for k, v in p["platforms"].items() if v.get("status") != "posted"]}
                       for p in lst if p.get("when") and p["when"] > end_today and any(v.get("status") != "posted" for v in p["platforms"].values())],
                      key=lambda x: x["when"])[:5]
    return {"tasks": tasks, "week": {"posted": _this_week_count(), "goal": int(prof.get("goal_per_week") or 5)},
            "tip": tip, "upcoming": upcoming, "totals": ins["totals"],
            "followers": sum(int(v or 0) for v in prof["followers"].values()), "last_coach": prof.get("last_coach")}


def mark_done(task_id, done=True):
    d = _read("done", {})
    today_s = datetime.now().strftime("%Y-%m-%d")
    d = {k: v for k, v in d.items() if v == today_s}
    if done:
        d[task_id] = today_s
    else:
        d.pop(task_id, None)
    _write("done", d)
    return d


# ---------------------------------------------------------------- media kit + pitches
def _k(n):
    n = int(n or 0)
    return f"{n / 1_000_000:.1f}M" if n >= 1_000_000 else f"{n / 1000:.1f}K" if n >= 10_000 else f"{n:,}"


def _esc(s):
    return (str(s or "")).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def media_kit():
    """One-page media kit as HTML (open it, then File > Print > Save as PDF)."""
    prof = profile()
    ins = insights()
    tot = ins["totals"]
    follow_total = sum(int(v or 0) for v in prof["followers"].values())
    plats = "".join(
        f"<div class='stat'><b>{_k(prof['followers'][p])}</b><span>{PLATFORMS[p]['label']}"
        f"{' · @' + _esc(prof['handles'][p].lstrip('@')) if prof['handles'].get(p) else ''}</span></div>"
        for p in ORDER if int(prof["followers"].get(p) or 0) > 0)
    top = "".join(f"<li><b>{_k(t['views'])} views</b> · {_esc(t['title'][:70])} <em>({PLATFORMS[t['platform']]['label']})</em></li>"
                  for t in ins["top"][:3])
    perf = ""
    if tot:
        perf = (f"<div class='stat'><b>{_k(tot['median_views'])}</b><span>typical views per video</span></div>"
                f"<div class='stat'><b>{_pct(tot['engagement'])}</b><span>engagement rate</span></div>"
                f"<div class='stat'><b>{_pct(tot['save_share'])}</b><span>save + share rate</span></div>")

    def block(title, body):
        return f"<section><h2>{title}</h2><p>{_esc(body).replace(chr(10), '<br>')}</p></section>" if body and body.strip() else ""

    html = f"""<!DOCTYPE html><html><head><meta charset="utf-8"><title>{_esc(prof['name'])} media kit</title>
<style>
@page {{ size: letter; margin: 0 }}
body {{ margin:0; font-family: -apple-system, 'Helvetica Neue', sans-serif; color:#0b2733; background:#fff }}
.page {{ max-width: 820px; margin: 0 auto; padding: 48px 56px }}
header {{ background: linear-gradient(135deg,#62e8c4 0%,#00aae4 60%,#ff6f61 130%); border-radius: 28px; padding: 36px 40px; color:#04202b }}
h1 {{ font-size: 44px; margin:0; letter-spacing:-1px }}
.tag {{ font-size: 18px; margin-top:6px; opacity:.85 }}
.meta {{ margin-top:14px; font-size:14px }}
.row {{ display:flex; flex-wrap:wrap; gap:14px; margin-top:24px }}
.stat {{ flex:1 1 140px; border:1.5px solid #d6efe9; border-radius:18px; padding:16px 18px }}
.stat b {{ display:block; font-size:28px; color:#0089b8 }}
.stat span {{ font-size:13px; color:#4c6b75 }}
h2 {{ font-size:14px; letter-spacing:.14em; text-transform:uppercase; color:#ff6f61; margin:30px 0 8px }}
p, li {{ font-size:15px; line-height:1.55 }}
ul {{ padding-left: 18px; margin: 0 }}
em {{ color:#4c6b75; font-style:normal }}
footer {{ margin-top:34px; padding-top:16px; border-top:1.5px solid #d6efe9; font-size:14px; display:flex; justify-content:space-between }}
@media print {{ .page {{ padding: 36px 44px }} }}
</style></head><body><div class="page">
<header><h1>{_esc(prof['name'])}</h1><div class="tag">{_esc(prof['tagline'])}</div>
<div class="meta">{_k(follow_total)} followers across {len([1 for p in ORDER if int(prof['followers'].get(p) or 0)])} platforms{' · ' + _esc(prof['location']) if prof.get('location') else ''}</div></header>
<div class="row">{plats}</div>
{'<h2>Performance</h2><div class="row">' + perf + '</div>' if perf else ''}
{'<h2>Top videos</h2><ul>' + top + '</ul>' if top else ''}
{block('Audience', prof.get('audience'))}
{block('What I make', ', '.join(prof['pillars']))}
{block('Brands I have worked with', prof.get('past_brands'))}
{block('Ways to work together', prof.get('services'))}
{block('Rates', prof.get('rates'))}
<footer><span>{_esc(prof.get('email'))}</span><span>{_esc(prof.get('website'))}</span><span>Updated {datetime.now().strftime('%B %Y')}</span></footer>
</div></body></html>"""
    MEDIAKIT_DIR.mkdir(parents=True, exist_ok=True)
    out = MEDIAKIT_DIR / "media-kit.html"
    out.write_text(html)
    return out


class PitchOut(BaseModel):
    subject: str
    body: str


PITCH_SYSTEM = """You write short brand pitch emails for Cole Curates, a travel and event planning creator.
Rules: under 140 words. Open with something specific about the brand (only what you are told, never invented facts).
One or two of her real numbers, picked to matter to this brand (saves/shares and audience fit beat raw follower counts).
One concrete content idea for them. A clear, easy ask (a quick call or sending her rates). Warm, confident, no begging,
no buzzwords. Sign off as Cole. Never invent numbers, past partners or results she did not give you."""


def pitch_email(api_key, brand_name, about_brand, idea=""):
    prof = profile()
    ins = insights()
    facts = {"followers": prof["followers"], "totals": ins["totals"], "top": ins["top"][:3],
             "audience": prof.get("audience"), "past_brands": prof.get("past_brands"), "services": prof.get("services")}
    if api_key:
        from . import ai
        content = f"Brand: {brand_name}\nWhat I know about them: {about_brand}\nMy idea (optional): {idea}\nMy facts: {json.dumps(facts, default=str)}"
        out = ai._parse(ai._client(api_key), ai._with_brand(PITCH_SYSTEM), content, PitchOut, effort="medium")
        return {**out.model_dump(), "source": "claude"}
    total = sum(int(v or 0) for v in prof["followers"].values())
    med = ins["totals"].get("median_views")
    nums = f"I reach {_k(total)} followers" + (f" and my videos typically get {_k(med)} views" if med else "")
    body = (f"Hi {brand_name} team,\n\n{about_brand.strip() + chr(10) + chr(10) if about_brand.strip() else ''}"
            f"I'm Cole from Cole Curates. I make whimsical, tropical travel and event content for people planning trips "
            f"they'll actually remember. {nums}.\n\n"
            f"{'Idea: ' + idea.strip() + chr(10) + chr(10) if idea.strip() else ''}"
            f"I'd love to put together a short video series for you. Could I send over my media kit and rates, or grab 15 minutes this week?\n\n"
            f"Cole\n{prof.get('website', '')}")
    return {"subject": f"Cole Curates x {brand_name}", "body": body, "source": "template"}


# ---------------------------------------------------------------- live sync + auto posting (Meta today)
def _iso(ts):
    if not ts:
        return None
    try:
        return datetime.strptime(ts.replace("Z", "+0000")[:24], "%Y-%m-%dT%H:%M:%S%z").timestamp()
    except ValueError:
        return _date(ts)


def merge_synced(platform, rows):
    """rows: [{media_id, url, caption, timestamp, stats}] from a platform API. Match Studio posts by media id or link."""
    lst = posts()
    added = updated = 0
    for row in rows:
        stats = {**row["stats"], "logged_at": time.time(), "source": "api"}
        post = next((p for p in lst if (p["platforms"].get(platform) or {}).get("media_id") == row["media_id"]), None) or \
            next((p for p in lst if row["url"] and (p["platforms"].get(platform) or {}).get("url") == row["url"]), None)
        if post:
            post.setdefault("stats", {})[platform] = stats
            ent = post["platforms"][platform]
            ent["media_id"], ent["status"] = row["media_id"], "posted"
            ent["url"] = ent.get("url") or row["url"]
            updated += 1
            continue
        when = _iso(row.get("timestamp"))
        title = re.sub(r"\s+", " ", row["caption"].split("\n")[0]).strip()[:120] or f"{PLATFORMS[platform]['label']} post"
        lst.append({"id": _id(), "title": title, "source": "import", "video": "", "cover": None, "pillar": guess_pillar(row["caption"]),
                    "hook": title, "when": None, "when_posted": when, "created": time.time(), "duration": None,
                    "platforms": {platform: {"caption": row["caption"], "status": "posted", "url": row["url"], "posted_at": when,
                                             "media_id": row["media_id"]}},
                    "stats": {platform: stats}})
        added += 1
    _write("posts", lst)
    return {"added": added, "updated": updated}


DIRECT = ("instagram", "facebook", "youtube")


def publish_direct(pid, platform, prog=lambda *a: None):
    from . import meta
    post = get_post(pid)
    ent = post["platforms"].get(platform)
    if not ent:
        raise ValueError(f"This post has no {PLATFORMS[platform]['label']} version.")
    if ent.get("status") == "posted":
        return post
    if ent.get("status") == "publishing" and time.time() - (ent.get("publishing_since") or 0) < 20 * 60:
        raise ValueError(f"This is already being posted to {PLATFORMS[platform]['label']}. Give it a minute.")
    cap = ent.get("caption", "")
    update_post(pid, {"platforms": {platform: {"status": "publishing", "error": "", "publishing_since": time.time()}}})
    try:
        if platform == "instagram":
            r = meta.publish_instagram(post.get("video"), cap, prog)
        elif platform == "facebook":
            r = meta.publish_facebook(post.get("video"), cap, None, prog)
        elif platform == "youtube":
            from . import youtube
            tags = re.findall(r"#(\w+)", cap)
            r = youtube.upload(post.get("video"), ent.get("title") or post["title"], cap, tags, prog)
        else:
            raise ValueError(f"{PLATFORMS[platform]['label']} can't post from Studio yet.")
    except Exception as e:
        update_post(pid, {"platforms": {platform: {"status": "draft", "error": str(e)}}})
        raise
    note = ""
    if r.get("privacy") and r["privacy"] != "public":
        note = ("Uploaded, but YouTube locked it to private because the Google project hasn't passed the YouTube API audit yet. "
                "Open it in YouTube Studio to check it; it can go public once the audit is approved.")
    return update_post(pid, {"platforms": {platform: {"status": "posted", "url": r.get("url", ""), "media_id": r.get("media_id"),
                                                      "error": "", "note": note}}})


_SCHED = {"started": False}


def start_scheduler():
    """While Studio is open: post anything due that's set to auto-post, and sync numbers every 6 hours."""
    import threading
    if _SCHED["started"]:
        return
    _SCHED["started"] = True
    # one auto-poster per Mac, even if two Studio windows are open, so nothing posts twice
    import fcntl
    SOCIAL_DIR.mkdir(parents=True, exist_ok=True)
    fh = open(SOCIAL_DIR / ".scheduler.lock", "w")
    try:
        fcntl.flock(fh, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        fh.close()
        return
    _SCHED["lock"] = fh
    # a post left "publishing" means Studio closed mid-upload: free it, but make her check before re-posting
    lst = posts()
    for p in lst:
        for plat, ent in p["platforms"].items():
            if ent.get("status") == "publishing":
                ent["status"], ent["auto"] = "draft", False
                ent["error"] = (f"Studio closed while this was posting. Check {PLATFORMS[plat]['label']} first: if it isn't there, post again.")
    _write("posts", lst)

    def loop():
        from . import meta
        while True:
            try:
                now = time.time()
                for p in posts():
                    if not p.get("when") or p["when"] > now or p.get("source") == "import":
                        continue
                    for plat, ent in p["platforms"].items():
                        if plat in DIRECT and ent.get("auto") and ent.get("status") in ("draft", "scheduled") and not ent.get("error"):
                            try:
                                publish_direct(p["id"], plat)
                            except Exception:
                                pass   # the error is saved on the post and shown in Studio
                from . import youtube
                for mod in (meta, youtube):
                    st = mod.status()
                    if st["connected"] and now - (st.get("last_sync") or 0) > 6 * 3600:
                        try:
                            mod.sync()
                        except Exception:
                            pass
            except Exception:
                pass
            time.sleep(60)

    threading.Thread(target=loop, daemon=True).start()
