"""Projects on disk: <data>/projects/<id>/{project.json, proxy.mp4, audio16k.wav, thumb.jpg}."""
import json, time, uuid, threading, traceback
from pathlib import Path
from .config import PROJECTS_DIR, EXPORTS_DIR, SETTINGS_FILE
from . import media, transcribe, story, render as rnd, ai

_lock = threading.Lock()
JOBS = {}


def pdir(pid):
    return PROJECTS_DIR / pid


def load(pid):
    return json.loads((pdir(pid) / "project.json").read_text())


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
            if pid:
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
         "hook": {"kicker": "", "text": "", "dur": 4.0}, "style": {}, "fixes": [], "settings": {"long_pause": 1.0},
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
        info = rnd.render(p, pdir(pid), out, lambda x: prog("rendering", x))
        q = load(pid)
        q.setdefault("exports", []).append({"path": str(out), "time": time.time(), **info})
        save(q)
        return {"path": str(out), **info}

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
