"""Projects on disk: <data>/projects/<id>/{project.json, proxy.mp4, audio16k.wav, thumb.jpg}."""
import json, time, uuid, threading, traceback
from pathlib import Path
from .config import PROJECTS_DIR, EXPORTS_DIR, SETTINGS_FILE, DATA_DIR
from . import media, transcribe, story, render as rnd, ai, brand, trips, cutout, library, postkit, segment

MUSIC_DIR = DATA_DIR / "music"
MUSIC_EXT = (".mp3", ".m4a", ".wav", ".aac", ".aif", ".aiff")

_lock = threading.Lock()
JOBS = {}


def pdir(pid):
    return PROJECTS_DIR / pid


def load(pid):
    p = json.loads((pdir(pid) / "project.json").read_text())
    if migrate(p):
        save(p)
    return p


STYLE_V = 3
OLD_FONTS = {"Inter SemiBold": "TikTok Sans SemiBold", "Bebas Neue": "TikTok Sans Bold",
             "Inter Display Bold": "TikTok Sans Bold Slant"}


def migrate(p):
    """Bring projects made by older versions up to date (better sentence flags, quieter default look)."""
    changed = story.migrate(p)
    v = p.get("style_v", 1)
    if v < STYLE_V:
        st = p.setdefault("style", {})
        if v < 2:
            # v0.4: nothing pops or sparkles unless Cole turns it on
            st.update(pop=False, pop_numbers=False, accents=False)
        if v < 3:
            # v0.5: TikTok Sans everywhere (Bebas was condensed, so the hook gets a smaller size)
            if st.get("hook_font") == "Bebas Neue" and st.get("hook_size"):
                st["hook_size"] = int(round(float(st["hook_size"]) * 0.8))
            for k in ("caption_font", "hook_font", "kicker_font", "topic_font"):
                if st.get(k) in OLD_FONTS:
                    st[k] = OLD_FONTS[st[k]]
        p["style_v"] = STYLE_V
        changed = True
    return changed


def save(p):
    p["updated"] = time.time()
    with _lock:
        tmp = pdir(p["id"]) / "project.json.tmp"
        tmp.write_text(json.dumps(p, indent=1))
        tmp.replace(pdir(p["id"]) / "project.json")
    return p


def list_projects():
    out = []
    for d in sorted(PROJECTS_DIR.iterdir(), key=lambda x: x.stat().st_mtime, reverse=True):
        f = d / "project.json"
        if f.exists():
            p = json.loads(f.read_text())
            out.append({k: p.get(k) for k in ("id", "name", "status", "duration", "created", "updated")})
    return out


def settings():
    return json.loads(SETTINGS_FILE.read_text()) if SETTINGS_FILE.exists() else {}


def save_settings(s):
    SETTINGS_FILE.write_text(json.dumps(s, indent=1))
    SETTINGS_FILE.chmod(0o600)


# ---------- jobs ----------
def _job(kind, pid, fn):
    jid = uuid.uuid4().hex[:10]
    JOBS[jid] = {"id": jid, "kind": kind, "project": pid, "progress": 0.0, "stage": "starting", "state": "running",
                 "error": None, "result": None}

    def prog(stage, x=None):
        JOBS[jid]["stage"] = stage
        if x is not None:
            JOBS[jid]["progress"] = round(x, 3)

    def run():
        try:
            JOBS[jid]["result"] = fn(prog)
            JOBS[jid]["state"], JOBS[jid]["progress"] = "done", 1.0
        except Exception as e:
            traceback.print_exc()
            JOBS[jid]["state"], JOBS[jid]["error"] = "error", str(e)
            if pid and kind != "behind":
                try:
                    p = load(pid); p["status"] = "error"; p["error"] = str(e); save(p)
                except Exception:
                    pass

    threading.Thread(target=run, daemon=True).start()
    return JOBS[jid]


def import_video(src_path, name=None):
    src = Path(src_path).expanduser()
    if not src.exists():
        raise FileNotFoundError(str(src))
    pid = time.strftime("%Y%m%d-%H%M%S") + "-" + uuid.uuid4().hex[:4]
    pdir(pid).mkdir(parents=True)
    p = {"id": pid, "name": name or src.stem, "source": str(src), "status": "importing", "created": time.time(),
         "hook": {"kicker": "", "text": "", "dur": 4.0}, "style": {}, "fixes": [], "settings": {}, "style_v": STYLE_V,
         "sentences": [], "order": [], "exports": []}
    save(p)

    def work(prog):
        info = media.probe(src)
        p.update(duration=info["duration"])
        save(p)
        prog("making a fast working copy", 0.0)
        media.make_proxy(src, pdir(pid) / "proxy.mp4", info, lambda x: prog("making a fast working copy", 0.5 * x))
        media.extract_audio(pdir(pid) / "proxy.mp4", pdir(pid) / "audio16k.wav")
        media.thumbnail(pdir(pid) / "proxy.mp4", pdir(pid) / "thumb.jpg", min(2.0, info["duration"] / 2))
        prog("transcribing your words", 0.5)
        tr = transcribe.transcribe(pdir(pid) / "audio16k.wav", info["duration"],
                                   lambda x: prog("transcribing your words", 0.5 + 0.48 * x))
        p["transcript"] = tr
        p["sentences"] = story.build_sentences(tr["words"])
        story.default_plan(p)
        p["status"] = "ready"
        save(p)
        return {"project": pid}

    return pid, _job("import", pid, work)


def export(pid):
    p = load(pid)

    def work(prog):
        safe = "".join(c for c in p["name"] if c.isalnum() or c in " -_").strip() or "video"
        n = len(p.get("exports", [])) + 1
        out = EXPORTS_DIR / f"{safe} v{n}.mp4"
        prog("rendering", 0.0)
        music = music_path(p.get("settings", {}).get("music"))
        info = rnd.render(p, pdir(pid), out, lambda x: prog("rendering", x), music=music,
                          music_db=float(p.get("settings", {}).get("music_db", -22)))
        info.pop("timeline", None)
        rnd.edit_notes(p, info, out, music)
        # post kit: caption, hashtags, comment prompt and a cover image, ready to post
        kit = p.get("postkit") or postkit.template_kit(p)
        info.update(postkit.write_files(kit, out, info.get("title_end", 0.0)))
        q = load(pid)
        q.setdefault("exports", []).append({"path": str(out), "time": time.time(), **info})
        save(q)
        return {"path": str(out), "postkit": kit, **info}

    return _job("export", pid, work)


def ai_cut(pid, target_seconds=75):
    p = load(pid)
    key = settings().get("anthropic_api_key")

    def work(prog):
        prog("Claude is reading your story", 0.2)
        q = ai.story_cut(p, key, target_seconds)
        save(q)
        return {"notes": q.get("ai_notes")}

    return _job("ai", pid, work)


# ---------- music ----------
def list_music():
    MUSIC_DIR.mkdir(parents=True, exist_ok=True)
    return sorted(f.name for f in MUSIC_DIR.iterdir() if f.suffix.lower() in MUSIC_EXT)


def music_path(name):
    if not name:
        return None
    f = (MUSIC_DIR / name).resolve()
    return f if f.parent == MUSIC_DIR.resolve() and f.exists() else None


# ---------- words to double-check before captions get burned in ----------
# Whisper is often "unsure" about tiny function words it still gets right; skip those so the list stays useful.
COMMON = set("""a an the and or but so if then than that this these those to of in on at by for from with about as into
over up down out off is am are was were be been being do does did done have has had i me my you your he him his she her
it its we us our they them their what who when where why how all any some no not yes yeah just like really very too also
can could will would should gonna wanna gotta um uh oh okay ok i'm you're it's that's there's we're they're i've i'll
don't can't didn't won't let's there here now well get got go going went put make made know think want one two""".split())


def doubtful_words(p, threshold=0.6, limit=15):
    words = p.get("transcript", {}).get("words", [])
    out = []
    seen = {w.lower() for w in p.get("checked", [])} | {f[0].lower().strip() for f in p.get("fixes", []) if f and f[0]}
    for s in p["sentences"]:
        if not s["keep"]:
            continue
        for i in range(s["w0"], s["w1"] + 1):
            w = words[i]
            key = w["w"].lower().strip(" .,!?;:\"")
            if w.get("p", 1) < threshold and key and key not in seen and key not in COMMON and len(key) > 1:
                seen.add(key)
                ctx = " ".join(x["w"] for x in words[max(s["w0"], i - 4):min(s["w1"], i + 4) + 1])
                out.append({"word": w["w"].strip(".,!?;:"), "sure": round(w.get("p", 0) * 100), "context": ctx, "time": w["s"]})
    out.sort(key=lambda x: x["sure"])
    return sorted(out[:limit], key=lambda x: x["time"])


# ---------- AI jobs ----------
def _key():
    return settings().get("anthropic_api_key")


def hook_lab(pid, viewer, goal, rounds=10):
    p = load(pid)

    def work(prog):
        prog(f"Claude is rewriting your hook {rounds} times", 0.2)
        res = ai.hook_lab(p, _key(), viewer, goal, rounds)
        q = load(pid)
        q["hook_lab"] = {"viewer": viewer, "goal": goal, **res}
        save(q)
        return res

    return _job("hooks", pid, work)


def apply_revision(p, r):
    ids = {s["id"] for s in p["sentences"]}
    changes = rnd.clean_look({c.key: c.value for c in r.look_changes})
    p["style"] = {**p.get("style", {}), **changes}
    if changes and "preset" not in changes:
        p["style"].pop("preset", None) if p["style"].get("preset") and any(k in rnd.PRESETS.get(p["style"]["preset"], {}) for k in changes) else None
    hook = dict(p.get("hook", {}))
    if r.hook_headline is not None:
        hook["text"] = r.hook_headline
    if r.hook_kicker is not None:
        hook["kicker"] = r.hook_kicker
    if r.hook_seconds is not None:
        hook["dur"] = max(1.5, min(8.0, float(r.hook_seconds)))
    p["hook"] = hook
    keep, cut = set(r.keep_sentence_ids) & ids, set(r.cut_sentence_ids) & ids
    labels = {l.sentence_id: (l.label.strip() or None) for l in r.labels if l.sentence_id in ids}
    for s in p["sentences"]:
        if s["id"] in keep:
            s["keep"] = True
        if s["id"] in cut:
            s["keep"] = False
        if s["id"] in labels:
            s["label"] = labels[s["id"]]
    if r.hook_sentence_ids is not None:
        new_hook = [i for i in r.hook_sentence_ids if i in ids]
        original = [s["id"] for s in p["sentences"]]
        rest = [i for i in original if i not in new_hook]
        p["order"] = new_hook + rest
        for s in p["sentences"]:
            s["hook"] = s["id"] in new_hook
            if s["hook"]:
                s["keep"] = True
    p.setdefault("revisions", []).append({"time": time.time(), "summary": r.summary})
    return p


def revise(pid, note):
    p = load(pid)
    style = {**rnd.DEFAULT_STYLE, **p.get("style", {})}

    def work(prog):
        prog("Claude is making your changes", 0.3)
        r = ai.revise(p, _key(), note, style, rnd.PRESETS, rnd.LOOK_RANGES)
        q = apply_revision(load(pid), r)
        q["revisions"][-1]["note"] = note
        save(q)
        return {"summary": r.summary}

    return _job("revise", pid, work)


LOOK_FILE = brand.BRAND_DIR / "my_look.json"


def my_look():
    return json.loads(LOOK_FILE.read_text()) if LOOK_FILE.exists() else None


def learn_style(urls):
    from . import references

    def work(prog):
        res = references.learn(urls, _key(), prog)
        look = dict(res["look"])
        hook_seconds = look.pop("hook_seconds", None)
        clean = rnd.clean_look(look)
        if hook_seconds:
            clean["hook_seconds"] = max(1.5, min(8.0, float(hook_seconds)))
        brand.BRAND_DIR.mkdir(parents=True, exist_ok=True)
        LOOK_FILE.write_text(json.dumps(clean, indent=1))
        return {**res, "look": clean}

    return _job("learn", None, work)


# ---------- photo / screenshot cards ----------
IMAGE_EXT = (".png", ".jpg", ".jpeg", ".webp", ".heic", ".heif")


def save_media(pid, name, data_iter_path):
    """Move an uploaded image into the project's media folder. iPhone HEIC photos become JPEG (macOS sips)."""
    import shutil, subprocess
    from .config import IS_MAC
    src = Path(data_iter_path)
    ext = Path(name).suffix.lower()
    if ext not in IMAGE_EXT:
        raise ValueError("Cards take photos or screenshots (PNG, JPG, WEBP or HEIC).")
    mdir = pdir(pid) / "media"
    mdir.mkdir(exist_ok=True)
    stem = uuid.uuid4().hex[:8]
    if ext in (".heic", ".heif"):
        if not IS_MAC:
            raise ValueError("HEIC photos need a Mac to convert. Export the photo as JPEG and try again.")
        dst = mdir / f"{stem}.jpg"
        subprocess.run(["sips", "-s", "format", "jpeg", str(src), "--out", str(dst)], check=True, capture_output=True)
        src.unlink(missing_ok=True)
    else:
        dst = mdir / f"{stem}{'.jpg' if ext == '.jpeg' else ext}"
        shutil.move(str(src), dst)
    from PIL import Image
    # Try to cut the object out of its background (products, props, people). If it works, the card shows
    # the cut-out (and it's saved to Cole's graphics library); if not, it stays a framed photo.
    cut = mdir / f"{stem}_cut.png"
    is_cut = False
    try:
        is_cut = cutout.make_cutout(dst, cut)
    except Exception:
        traceback.print_exc()
    use = cut if is_cut else dst
    with Image.open(use) as im:
        w, h = im.size
    lib = None
    if is_cut:
        try:
            lib = library.add_mine(cut, Path(name).stem)
        except Exception:
            traceback.print_exc()
    return {"file": use.name, "w": w, "h": h, "cutout": is_cut, "original": dst.name, "library": lib}


def media_from_library(pid, item_id):
    import shutil
    from PIL import Image
    src = library.path(item_id)
    if not src:
        raise ValueError("That graphic isn't in the library any more.")
    mdir = pdir(pid) / "media"
    mdir.mkdir(exist_ok=True)
    dst = mdir / f"lib_{uuid.uuid4().hex[:8]}.png"
    shutil.copy(src, dst)
    with Image.open(dst) as im:
        w, h = im.size
    return {"file": dst.name, "w": w, "h": h, "cutout": True}


# ---------- script coach (before filming) ----------
SCRIPTS_DIR = DATA_DIR / "scripts"


def script_coach(script, viewer, goal, rounds=10):
    def work(prog):
        prog(f"Claude is rewriting your script {rounds} times", 0.2)
        res = ai.script_coach(script, viewer, goal, _key(), rounds)
        rec = {"id": uuid.uuid4().hex[:8], "time": time.time(), "script": script, "viewer": viewer, "goal": goal, **res}
        SCRIPTS_DIR.mkdir(parents=True, exist_ok=True)
        (SCRIPTS_DIR / f"{int(rec['time'])}-{rec['id']}.json").write_text(json.dumps(rec, indent=1))
        return rec

    return _job("script", None, work)


def list_scripts(n=20):
    if not SCRIPTS_DIR.exists():
        return []
    files = sorted(SCRIPTS_DIR.glob("*.json"), reverse=True)[:n]
    return [json.loads(f.read_text()) for f in files]


# ---------- trip shot lists (before a trip) ----------
def make_trip(name, locations, vibe, use_ai=True):
    """Claude plans the windows when there's a key; otherwise the built-in template does, instantly."""
    if not use_ai or not _key():
        return {"trip": trips.new_trip(name, locations, vibe, trips.template_plan(locations), "template"), "job": None}

    def work(prog):
        prog(f"Claude is planning {len(locations)} capture windows", 0.2)
        plan = trips.clean_plan(ai.trip_shots(name, locations, vibe, _key()), locations)
        return trips.new_trip(name, locations, vibe, plan, "claude")

    return {"trip": None, "job": _job("trip", None, work)}


# ---------- post kit + text behind me ----------
def make_postkit(pid):
    p = load(pid)
    kit = postkit.make(p, settings().get("anthropic_api_key"))
    q = load(pid)
    q["postkit"] = kit
    save(q)
    return kit


def _title_plan(p):
    a = story.Audio(pdir(p["id"]) / "audio16k.wav")
    clips = story.plan_clips(p, a)
    return clips, float(p.get("hook", {}).get("dur", 4.0))


def behind_status(pid):
    p = load(pid)
    clips, hd = _title_plan(p)
    inf = segment.info(pdir(pid), clips, hd)
    return {"available": segment.available(), "ready": bool(inf), **(inf or {})}


def prepare_behind(pid):
    p = load(pid)
    running = next((j for j in JOBS.values() if j["kind"] == "behind" and j["project"] == pid
                    and j["state"] == "running"), None)
    if running:   # flipping the switch twice must not start a second build
        return running

    def work(prog):
        prog("finding you in the title frames", 0.05)
        clips, hd = _title_plan(p)
        d = segment.person_masks(pdir(pid), pdir(pid) / "proxy.mp4", clips, hd,
                                 lambda x: prog("finding you in the title frames", x))
        if not d:
            raise RuntimeError("Couldn't find you in the frames on this computer, so the title stays in front.")
        return segment.info(pdir(pid), clips, hd)

    return _job("behind", pid, work)
