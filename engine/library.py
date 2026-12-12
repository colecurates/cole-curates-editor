"""Graphics library: cut-out graphics Cole can drop beside her head in any video.

- Studio pack (assets/library/): on-brand stickers that ship with the app (index.json has labels and tags)
- My cut-outs (<data>/library/): every photo Cole cuts out is kept here so she can reuse it
"""
import json, re, shutil, time, uuid
from pathlib import Path
from .config import DATA_DIR, ROOT

PACK_DIR = ROOT / "assets" / "library"
MINE_DIR = DATA_DIR / "library"


def _safe(name):
    return re.sub(r"[^\w\-]+", "-", name).strip("-")[:60] or uuid.uuid4().hex[:8]


def _pack_index():
    f = PACK_DIR / "index.json"
    if f.exists():
        return json.loads(f.read_text())
    return [{"name": p.stem, "label": p.stem.replace("-", " "), "tags": []} for p in sorted(PACK_DIR.glob("*.png"))]


def items():
    pack = [{"id": f"pack/{x['name']}", "label": x["label"], "tags": x.get("tags", [])}
            for x in _pack_index() if (PACK_DIR / f"{x['name']}.png").exists()]
    mine = []
    if MINE_DIR.exists():
        for p in sorted(MINE_DIR.glob("*.png"), key=lambda f: f.stat().st_mtime, reverse=True):
            meta = p.with_suffix(".json")
            label = json.loads(meta.read_text()).get("label") if meta.exists() else p.stem
            mine.append({"id": f"mine/{p.stem}", "label": label, "tags": []})
    return {"pack": pack, "mine": mine}


def path(item_id):
    kind, _, name = (item_id or "").partition("/")
    base = {"pack": PACK_DIR, "mine": MINE_DIR}.get(kind)
    if not base or not re.fullmatch(r"[\w\-]+", name or ""):
        return None
    f = base / f"{name}.png"
    return f if f.is_file() else None


def add_mine(png, label):
    MINE_DIR.mkdir(parents=True, exist_ok=True)
    stem = f"{_safe(label)}-{uuid.uuid4().hex[:4]}"
    dst = MINE_DIR / f"{stem}.png"
    shutil.copy(png, dst)
    dst.with_suffix(".json").write_text(json.dumps({"label": label[:40], "time": time.time()}))
    return {"id": f"mine/{stem}", "label": label[:40], "tags": []}


def delete_mine(item_id):
    f = path(item_id)
    if f and f.parent == MINE_DIR:
        f.unlink(missing_ok=True)
        f.with_suffix(".json").unlink(missing_ok=True)
        return True
    return False
