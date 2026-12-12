"""Local API + UI server for Cole Curates Studio (binds to 127.0.0.1 only)."""
import subprocess, time
from pathlib import Path
from typing import Optional, List, Any
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from starlette.concurrency import run_in_threadpool
from pydantic import BaseModel
from engine import projects as P, trips as T
from engine.config import UI_DIST, IS_MAC, EXPORTS_DIR, DATA_DIR
IMPORTS_DIR = DATA_DIR / "imports"
from engine.render import DEFAULT_STYLE

app = FastAPI(title="Cole Curates Studio")


class ImportReq(BaseModel):
    path: str
    name: Optional[str] = None


class AiReq(BaseModel):
    target_seconds: int = 75


class SettingsReq(BaseModel):
    anthropic_api_key: Optional[str] = None


class HookReq(BaseModel):
    viewer: str = ""
    goal: str = "views"
    rounds: int = 10


class ReviseReq(BaseModel):
    note: str


class LearnReq(BaseModel):
    urls: List[str]


class ScriptReq(BaseModel):
    script: str
    viewer: str = ""
    goal: str = "shares"
    rounds: int = 10


class LibPick(BaseModel):
    id: str


class PlanReq(BaseModel):
    sentences: Optional[List[Any]] = None
    order: Optional[List[str]] = None


class TripReq(BaseModel):
    name: str = ""
    locations: List[str]
    vibe: str = ""
    use_ai: bool = True


class TripPatch(BaseModel):
    name: Optional[str] = None
    checked: Optional[dict] = None
    plan: Optional[dict] = None


def _need_key():
    import os
    if not P.settings().get("anthropic_api_key") and not os.environ.get("ANTHROPIC_API_KEY"):
        raise HTTPException(400, "Add your Anthropic API key in Settings first.")


async def _stream_to(request: Request, dst: Path, limit_mb: int):
    n = 0
    with open(dst, "wb") as f:
        async for chunk in request.stream():
            n += len(chunk)
            if n > limit_mb * 1024 * 1024:
                f.close()
                dst.unlink(missing_ok=True)
                raise HTTPException(413, f"That file is over {limit_mb} MB.")
            f.write(chunk)


def _get(pid):
    try:
        return P.load(pid)
    except FileNotFoundError:
        raise HTTPException(404, "project not found")


@app.get("/api/health")
def health():
    from engine.config import ffmpeg_bin, ffmpeg_has_libass
    try:
        ff = ffmpeg_bin()
    except RuntimeError:
        return {"ok": False, "ffmpeg": None, "captions": False}
    return {"ok": True, "ffmpeg": ff, "captions": ffmpeg_has_libass()}


@app.get("/api/projects")
def projects():
    return P.list_projects()


@app.post("/api/projects")
def create(req: ImportReq):
    try:
        pid, job = P.import_video(req.path, req.name)
    except FileNotFoundError:
        raise HTTPException(400, f"Can't find that file: {req.path}")
    return {"project": pid, "job": job}


@app.put("/api/upload")
async def upload(request: Request, name: str = "video.mov"):
    """Browser fallback when there's no file path (drag & drop): stream the file to the data folder."""
    safe = "".join(c for c in Path(name).name if c.isalnum() or c in " ._-") or "video.mov"
    IMPORTS_DIR.mkdir(parents=True, exist_ok=True)
    dst = IMPORTS_DIR / f"{int(time.time())}-{safe}"
    with open(dst, "wb") as f:
        async for chunk in request.stream():
            f.write(chunk)
    pid, job = P.import_video(str(dst), Path(safe).stem)
    return {"project": pid, "job": job}


@app.get("/api/projects/{pid}")
def get_project(pid: str):
    p = _get(pid)
    p.pop("transcript", None)
    return {**p, "style": {**DEFAULT_STYLE, **p.get("style", {})}}


@app.get("/api/projects/{pid}/words")
def words(pid: str):
    return _get(pid).get("transcript", {}).get("words", [])


@app.put("/api/projects/{pid}")
def update(pid: str, body: dict):
    p = _get(pid)
    for k in ("name", "sentences", "order", "hook", "style", "fixes", "settings", "emphasis", "cards", "checked"):
        if k in body:
            p[k] = body[k]
    P.save(p)
    return {"ok": True}


@app.post("/api/projects/{pid}/ai-cut")
def ai_cut(pid: str, req: AiReq):
    _get(pid)
    _need_key()
    return P.ai_cut(pid, req.target_seconds)


@app.post("/api/projects/{pid}/hooks")
def hooks(pid: str, req: HookReq):
    _get(pid)
    _need_key()
    return P.hook_lab(pid, req.viewer, req.goal, max(3, min(req.rounds, 12)))


@app.post("/api/projects/{pid}/revise")
def revise(pid: str, req: ReviseReq):
    _get(pid)
    _need_key()
    if not req.note.strip():
        raise HTTPException(400, "Tell me what to change.")
    return P.revise(pid, req.note.strip())


@app.get("/api/projects/{pid}/check-words")
def check_words(pid: str):
    return P.doubtful_words(_get(pid))


@app.put("/api/projects/{pid}/media")
async def upload_media(pid: str, request: Request, name: str = "card.png"):
    _get(pid)
    tmp = P.pdir(pid) / f"upload-{int(time.time() * 1000)}{Path(name).suffix.lower()}"
    await _stream_to(request, tmp, 60)
    try:
        return await run_in_threadpool(P.save_media, pid, name, tmp)
    except ValueError as e:
        tmp.unlink(missing_ok=True)
        raise HTTPException(400, str(e))


@app.get("/api/projects/{pid}/media/{fname}")
def media_file(pid: str, fname: str):
    f = (P.pdir(pid) / "media" / fname).resolve()
    if f.parent != (P.pdir(pid) / "media").resolve() or not f.is_file():
        raise HTTPException(404)
    return FileResponse(f)


@app.post("/api/projects/{pid}/media/library")
def media_from_library(pid: str, req: LibPick):
    _get(pid)
    try:
        return P.media_from_library(pid, req.id)
    except ValueError as e:
        raise HTTPException(404, str(e))


_AUDIO = {}


@app.post("/api/projects/{pid}/plan")
def plan(pid: str, req: PlanReq):
    """The exact clips the export will use, so the preview plays what gets rendered."""
    from engine import story
    p = _get(pid)
    if "transcript" not in p:
        return []
    if req.sentences is not None:
        p["sentences"] = req.sentences
    if req.order is not None:
        p["order"] = req.order
    if pid not in _AUDIO:
        if len(_AUDIO) >= 2:
            _AUDIO.pop(next(iter(_AUDIO)))
        _AUDIO[pid] = story.Audio(P.pdir(pid) / "audio16k.wav")
    try:
        return story.plan_clips(p, _AUDIO[pid])
    except (KeyError, IndexError):
        return []


# ---------- graphics library ----------
@app.get("/api/library")
def library_items():
    from engine import library
    return library.items()


@app.get("/api/library/file")
def library_file(id: str):
    from engine import library
    f = library.path(id)
    if not f:
        raise HTTPException(404)
    return FileResponse(f, media_type="image/png", headers={"Cache-Control": "max-age=3600"})


@app.put("/api/library")
async def library_add(request: Request, name: str = "graphic.png"):
    from engine import library, cutout
    ext = Path(name).suffix.lower()
    if ext not in P.IMAGE_EXT:
        raise HTTPException(400, "Use a photo or screenshot (PNG, JPG, WEBP or HEIC).")
    IMPORTS_DIR.mkdir(parents=True, exist_ok=True)
    tmp = IMPORTS_DIR / f"lib-{int(time.time() * 1000)}{ext}"
    await _stream_to(request, tmp, 60)
    src = tmp
    try:
        if ext in (".heic", ".heif") and IS_MAC:
            src = tmp.with_suffix(".jpg")
            subprocess.run(["sips", "-s", "format", "jpeg", str(tmp), "--out", str(src)], check=True, capture_output=True)
        cut = tmp.with_name(tmp.stem + "_cut.png")
        ok = await run_in_threadpool(cutout.make_cutout, src, cut)
        if not ok:
            raise HTTPException(400, "Couldn't cut that one out. It works best with one object or person in the photo.")
        item = library.add_mine(cut, Path(name).stem)
        cut.unlink(missing_ok=True)
        return item
    finally:
        tmp.unlink(missing_ok=True)
        if src != tmp:
            src.unlink(missing_ok=True)


@app.delete("/api/library")
def library_delete(id: str):
    from engine import library
    if not library.delete_mine(id):
        raise HTTPException(404)
    return {"ok": True}


# ---------- brand brain, looks, music, script coach ----------
@app.get("/api/brand")
def get_brand():
    from engine import brand
    return {"docs": brand.all_docs(), "look": P.my_look()}


@app.put("/api/brand")
def put_brand(body: dict):
    from engine import brand
    for k in brand.DOCS:
        if isinstance(body.get(k), str):
            brand.write(k, body[k])
    return get_brand()


@app.post("/api/brand/learn")
def learn(req: LearnReq):
    _need_key()
    urls = [u.strip() for u in req.urls if u.strip().startswith("http")][:6]
    if not urls:
        raise HTTPException(400, "Paste 1 to 6 reel links.")
    return P.learn_style(urls)


@app.get("/api/presets")
def presets():
    from engine.render import PRESETS
    return PRESETS


@app.get("/api/music")
def music():
    return P.list_music()


@app.put("/api/music")
async def upload_music(request: Request, name: str = "track.mp3"):
    safe = "".join(c for c in Path(name).name if c.isalnum() or c in " ._-") or "track.mp3"
    if Path(safe).suffix.lower() not in P.MUSIC_EXT:
        raise HTTPException(400, "Music can be MP3, M4A, WAV, AAC or AIFF.")
    P.MUSIC_DIR.mkdir(parents=True, exist_ok=True)
    await _stream_to(request, P.MUSIC_DIR / safe, 200)
    return {"name": safe, "all": P.list_music()}


@app.get("/api/music/file")
def music_file(name: str):
    f = P.music_path(name)
    if not f:
        raise HTTPException(404)
    return FileResponse(f)


@app.post("/api/script-coach")
def script_coach(req: ScriptReq):
    _need_key()
    if len(req.script.strip()) < 10:
        raise HTTPException(400, "Paste your script or idea first.")
    return P.script_coach(req.script.strip(), req.viewer.strip(), req.goal, max(3, min(req.rounds, 12)))


@app.get("/api/scripts")
def scripts():
    return P.list_scripts()


# ---------- trip shot lists ----------
def _trip(tid):
    try:
        return T.load(tid)
    except KeyError:
        raise HTTPException(404, "trip not found")


@app.get("/api/trips")
def trips():
    return T.list_trips()


@app.post("/api/trips")
def make_trip(req: TripReq):
    locs = T.parse_locations(req.locations)
    if not locs:
        raise HTTPException(400, "Add at least one place, one per line.")
    return P.make_trip(req.name.strip(), locs, req.vibe.strip()[:300], req.use_ai)


@app.get("/api/trips/{tid}")
def get_trip(tid: str):
    return _trip(tid)


@app.put("/api/trips/{tid}")
def put_trip(tid: str, req: TripPatch):
    t = _trip(tid)
    if req.name is not None:
        t["name"] = req.name.strip()[:60] or t["name"]
    if req.checked is not None:
        t["checked"] = {str(k): bool(v) for k, v in req.checked.items()}
    if req.plan is not None:
        t["plan"] = T.clean_plan(req.plan, t["locations"])
    return T.save(t)


@app.delete("/api/trips/{tid}")
def delete_trip(tid: str):
    _trip(tid)
    T.delete(tid)
    return {"ok": True}


@app.get("/api/trips/{tid}/text")
def trip_text(tid: str):
    return {"text": T.as_text(_trip(tid))}


@app.get("/api/trips/{tid}/card/{i}")
def trip_card(tid: str, i: int):
    import io
    from fastapi.responses import Response
    t = _trip(tid)
    if not 0 <= i < len(t["plan"]["locations"]):
        raise HTTPException(404)
    buf = io.BytesIO()
    T.render_card(t, i).save(buf, "PNG")
    return Response(buf.getvalue(), media_type="image/png", headers={"Cache-Control": "no-store"})


@app.post("/api/trips/{tid}/send")
def send_trip(tid: str):
    res = T.send_to_phone(_trip(tid))
    if IS_MAC:
        subprocess.run(["open", res["folder"]])
    return res


@app.post("/api/projects/{pid}/postkit")
def make_postkit(pid: str):
    _get(pid)
    return P.make_postkit(pid)


@app.get("/api/projects/{pid}/behind")
def behind_status(pid: str):
    _get(pid)
    return P.behind_status(pid)


@app.post("/api/projects/{pid}/behind")
def behind_prepare(pid: str):
    _get(pid)
    return P.prepare_behind(pid)


@app.get("/api/projects/{pid}/masks/{key}/{fname}")
def mask_file(pid: str, key: str, fname: str):
    root = (P.pdir(pid) / "masks").resolve()
    f = (root / key / fname).resolve()
    if f.parent.parent != root or not f.is_file() or f.suffix != ".png":
        raise HTTPException(404)
    return FileResponse(f, media_type="image/png", headers={"Cache-Control": "max-age=3600"})


@app.get("/api/exports/cover")
def export_cover(path: str):
    f = Path(path).resolve()
    if EXPORTS_DIR.resolve() not in f.parents or not f.exists() or f.suffix != ".jpg":
        raise HTTPException(404)
    return FileResponse(f, media_type="image/jpeg")


@app.post("/api/projects/{pid}/export")
def export(pid: str):
    _get(pid)
    return P.export(pid)


@app.get("/api/jobs/{jid}")
def job(jid: str):
    if jid not in P.JOBS:
        raise HTTPException(404, "job not found")
    return P.JOBS[jid]


@app.get("/api/projects/{pid}/proxy")
def proxy(pid: str):
    f = P.pdir(pid) / "proxy.mp4"
    if not f.exists():
        raise HTTPException(404)
    return FileResponse(f, media_type="video/mp4")


@app.get("/api/projects/{pid}/thumb")
def thumb(pid: str):
    f = P.pdir(pid) / "thumb.jpg"
    if not f.exists():
        raise HTTPException(404)
    return FileResponse(f, media_type="image/jpeg")


@app.get("/api/exports/file")
def export_file(path: str):
    f = Path(path).resolve()
    if EXPORTS_DIR.resolve() not in f.parents or not f.exists():
        raise HTTPException(404)
    return FileResponse(f, media_type="video/mp4")


@app.post("/api/reveal")
def reveal(body: dict):
    f = Path(body.get("path", "")).resolve()
    if EXPORTS_DIR.resolve() not in f.parents and f != EXPORTS_DIR.resolve():
        raise HTTPException(400)
    if IS_MAC:
        subprocess.run(["open", "-R", str(f)])
    return {"ok": True}


@app.get("/api/settings")
def get_settings():
    s = P.settings()
    k = s.get("anthropic_api_key")
    return {"has_api_key": bool(k), "api_key_hint": ("…" + k[-4:]) if k else None}


@app.put("/api/settings")
def put_settings(req: SettingsReq):
    s = P.settings()
    if req.anthropic_api_key is not None:
        s["anthropic_api_key"] = req.anthropic_api_key.strip()
    P.save_settings(s)
    return get_settings()


# ---------------------------------------------------------------- social media manager
from engine import social as S
from fastapi.responses import HTMLResponse


def _key():
    import os
    return P.settings().get("anthropic_api_key") or os.environ.get("ANTHROPIC_API_KEY")


def _post(pid):
    try:
        return S.get_post(pid)
    except KeyError:
        raise HTTPException(404, "post not found")


@app.get("/api/social/today")
def social_today():
    return S.today()


@app.post("/api/social/done")
def social_done(body: dict):
    return S.mark_done(str(body.get("id", "")), bool(body.get("done", True)))


@app.get("/api/social/platforms")
def social_platforms():
    return {"platforms": S.PLATFORMS, "order": S.ORDER}


@app.get("/api/social/profile")
def social_profile():
    return S.profile()


@app.put("/api/social/profile")
def social_profile_save(body: dict):
    return S.save_profile(body)


@app.get("/api/social/ideas")
def social_ideas():
    return S.ideas()


@app.post("/api/social/ideas")
def social_idea_add(body: dict):
    return S.add_idea(body)


@app.put("/api/social/ideas/{iid}")
def social_idea_update(iid: str, body: dict):
    try:
        return S.update_idea(iid, body)
    except KeyError:
        raise HTTPException(404, "idea not found")


@app.delete("/api/social/ideas/{iid}")
def social_idea_delete(iid: str):
    S.delete_idea(iid)
    return {"ok": True}


@app.post("/api/social/ideas/generate")
def social_idea_generate(body: dict):
    key = _key()
    count = max(3, min(int(body.get("count", 7)), 12))
    return P._job("ideas", None, lambda prog: S.generate_ideas(key, count, prog))


@app.get("/api/social/posts")
def social_posts():
    return S.posts()


@app.post("/api/social/posts")
def social_post_new(body: dict):
    project = _get(body["project_id"]) if body.get("project_id") else None
    key = _key() if project else None
    if key:
        return P._job("post", None, lambda prog: S.new_post(body, key, project))
    return {"post": S.new_post(body, None, project)}


@app.put("/api/social/posts/{pid}")
def social_post_update(pid: str, body: dict):
    _post(pid)
    return S.update_post(pid, body)


@app.delete("/api/social/posts/{pid}")
def social_post_delete(pid: str):
    S.delete_post(pid)
    return {"ok": True}


@app.post("/api/social/posts/{pid}/rewrite")
def social_post_rewrite(pid: str):
    _need_key()
    post = _post(pid)
    project = _get(post["project_id"]) if post.get("project_id") else {"name": post["title"]}
    key = _key()

    def run(prog):
        prog("Writing captions", 0.3)
        kit = {**(project.get("postkit") or {}), "hook": post.get("hook", ""), "caption": post.get("hook") or post["title"]}
        copy = S.ai_copy(key, post["title"], kit, S._transcript(project), list(post["platforms"]))
        return S.update_post(pid, {"platforms": {k: v for k, v in copy.items() if k in post["platforms"]}})
    return P._job("rewrite", None, run)


@app.post("/api/social/posts/{pid}/handoff")
def social_post_handoff(pid: str, body: dict):
    """Assisted posting: show the video in Finder and open the platform's upload page. The UI copies the caption."""
    post = _post(pid)
    plat = body.get("platform")
    if plat not in S.PLATFORMS:
        raise HTTPException(400, "unknown platform")
    url = S.PLATFORMS[plat]["upload"]
    if plat == "tiktok" and S.profile().get("tiktok_via") == "metricool":
        url = S.METRICOOL_PLANNER
    if IS_MAC:
        v = Path(post.get("video") or "")
        if v.exists():
            subprocess.run(["open", "-R", str(v)])
        subprocess.run(["open", url])
    return {"url": url, "video": post.get("video")}


@app.get("/api/social/posts/{pid}/video")
def social_post_video(pid: str):
    v = Path(_post(pid).get("video") or "").resolve()
    if EXPORTS_DIR.resolve() not in v.parents or not v.exists():
        raise HTTPException(404)
    return FileResponse(v, media_type="video/mp4")


@app.put("/api/social/posts/{pid}/stats")
def social_post_stats(pid: str, body: dict):
    _post(pid)
    plat = body.pop("platform", None)
    if plat not in S.PLATFORMS:
        raise HTTPException(400, "unknown platform")
    return S.log_stats(pid, plat, body)


@app.put("/api/social/import")
async def social_import(request: Request, platform: str):
    raw = await request.body()
    if len(raw) > 20 * 1024 * 1024:
        raise HTTPException(413, "That file is over 20 MB.")
    try:
        return S.import_csv(raw.decode("utf-8", errors="replace"), platform)
    except ValueError as e:
        raise HTTPException(400, str(e))


@app.get("/api/social/insights")
def social_insights():
    return S.insights()


@app.post("/api/social/coach")
def social_coach():
    _need_key()
    key = _key()
    return P._job("coach", None, lambda prog: S.coach(key))


@app.post("/api/social/mediakit")
def social_mediakit():
    out = S.media_kit()
    if IS_MAC:
        subprocess.run(["open", str(out)])
    return {"path": str(out)}


@app.get("/api/social/mediakit", response_class=HTMLResponse)
def social_mediakit_view():
    return S.media_kit().read_text()


@app.post("/api/social/pitch")
def social_pitch(body: dict):
    key = _key()
    brand_name, about, idea = body.get("brand", "").strip(), body.get("about", ""), body.get("idea", "")
    if not brand_name:
        raise HTTPException(400, "Which brand?")
    if key:
        return P._job("pitch", None, lambda prog: S.pitch_email(key, brand_name, about, idea))
    return {"pitch": S.pitch_email(None, brand_name, about, idea)}


# ---------------------------------------------------------------- connected accounts (Meta: Instagram + Facebook)
from engine import meta as M


@app.on_event("startup")
def _social_scheduler():
    S.start_scheduler()


def _meta(fn, *a, **kw):
    try:
        return fn(*a, **kw)
    except M.MetaError as e:
        raise HTTPException(400, str(e))


@app.get("/api/connect/meta")
def meta_status():
    return M.status()


@app.post("/api/connect/meta")
def meta_connect(body: dict):
    return _meta(M.connect, body.get("app_id"), body.get("app_secret"), body.get("token"), body.get("page_id"))


@app.delete("/api/connect/meta")
def meta_disconnect():
    return M.disconnect()


@app.post("/api/connect/meta/sync")
def meta_sync():
    _meta(M._need, "fb")
    return P._job("sync", None, lambda prog: M.sync(prog))


@app.post("/api/social/posts/{pid}/publish")
def social_publish(pid: str, body: dict):
    post = _post(pid)
    plat = body.get("platform")
    if plat not in S.DIRECT:
        raise HTTPException(400, "That platform can't post from Studio yet.")
    if plat not in post["platforms"]:
        raise HTTPException(400, "This post has no version for that platform.")
    if plat == "youtube":
        _yt(YT._token)
    else:
        _meta(M._need, "ig" if plat == "instagram" else "fb")
    return P._job("publish", None, lambda prog: S.publish_direct(pid, plat, prog))


# ---------------------------------------------------------------- YouTube
from engine import youtube as YT
from fastapi.responses import HTMLResponse as _HTML


def _yt(fn, *a, **kw):
    try:
        return fn(*a, **kw)
    except YT.YTError as e:
        raise HTTPException(400, str(e))


@app.get("/api/connect/youtube")
def yt_status():
    return YT.status()


@app.post("/api/connect/youtube/client")
def yt_client(body: dict):
    return _yt(YT.set_client, body.get("json"), body.get("client_id"), body.get("client_secret"))


@app.post("/api/connect/youtube/start")
def yt_start(request: Request):
    port = request.url.port or 80
    url = _yt(YT.auth_url, f"http://127.0.0.1:{port}/api/connect/youtube/callback")
    if IS_MAC:
        subprocess.run(["open", url])
    return {"url": url}


@app.get("/api/connect/youtube/callback", response_class=_HTML)
def yt_callback(code: str = "", state: str = "", error: str = ""):
    def page(title, msg):
        return (f"<html><body style='font-family:-apple-system,sans-serif;background:#08131f;color:#e8f6f3;display:grid;"
                f"place-items:center;height:100vh;margin:0'><div style='max-width:460px;text-align:center'><h2>{title}</h2>"
                f"<p style='opacity:.8'>{msg}</p></div></body></html>")
    if error:
        return page("YouTube wasn't connected", f"Google said: {error}. Close this tab and try again in Studio.")
    try:
        st = YT.finish(code, state)
    except YT.YTError as e:
        return page("YouTube wasn't connected", str(e))
    try:
        P._job("sync", None, lambda prog: YT.sync(prog))
    except Exception:
        pass
    return page("YouTube is connected", f"Channel: {st.get('channel_title')}. You can close this tab and go back to Studio.")


@app.delete("/api/connect/youtube")
def yt_disconnect():
    return YT.disconnect()


@app.post("/api/connect/youtube/sync")
def yt_sync():
    _yt(YT._token)
    return P._job("sync", None, lambda prog: YT.sync(prog))


if UI_DIST.exists():
    app.mount("/", StaticFiles(directory=UI_DIST, html=True), name="ui")
