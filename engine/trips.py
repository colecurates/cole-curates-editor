"""Trip shot lists: before a trip, plan one short capture window per place (arrival, detail, reaction + 3 hooks),
so Cole films for two minutes and then puts the phone away.

Trips live in <data>/trips/<id>.json. Phone cards (one PNG per place, sized for an iPhone lock screen) and a
plain-text copy are written to <data>/shotlists/<trip>/ and, when iCloud Drive is on, to
iCloud Drive/Cole Curates/Shot lists/<trip>/ so they show up in the Files app on Cole's phone.
"""
import json, re, shutil, time, uuid
from functools import lru_cache
from pathlib import Path
from .config import DATA_DIR, FONTS, ROOT

TRIPS_DIR = DATA_DIR / "trips"
CARDS_DIR = DATA_DIR / "shotlists"
ICLOUD = Path.home() / "Library" / "Mobile Documents" / "com~apple~CloudDocs"
KINDS = ("arrival", "detail", "reaction")
REMINDER = "Three clips, two minutes, then put the phone away and be there."


# ---------- storage ----------
def _path(tid):
    if not re.fullmatch(r"[a-f0-9]{8}", tid or ""):
        raise KeyError(tid)
    return TRIPS_DIR / f"{tid}.json"


def load(tid):
    f = _path(tid)
    if not f.exists():
        raise KeyError(tid)
    return json.loads(f.read_text())


def save(t):
    TRIPS_DIR.mkdir(parents=True, exist_ok=True)
    t["updated"] = time.time()
    tmp = _path(t["id"]).with_suffix(".tmp")
    tmp.write_text(json.dumps(t, indent=1))
    tmp.replace(_path(t["id"]))
    return t


def delete(tid):
    _path(tid).unlink(missing_ok=True)


def list_trips():
    if not TRIPS_DIR.exists():
        return []
    out = []
    for f in sorted(TRIPS_DIR.glob("*.json"), key=lambda x: x.stat().st_mtime, reverse=True):
        t = json.loads(f.read_text())
        total = sum(len(l["shots"]) for l in t["plan"]["locations"])
        done = sum(1 for v in t.get("checked", {}).values() if v)
        out.append({"id": t["id"], "name": t["name"], "created": t["created"], "places": len(t["plan"]["locations"]),
                    "total": total, "done": done, "source": t.get("source")})
    return out


def parse_locations(lines):
    """'Playa Paraiso - sunset swim' -> {name: 'Playa Paraiso', note: 'sunset swim'}. Max 12 places."""
    out = []
    for raw in lines:
        s = re.sub(r"^\s*(?:[-•*]|\d+[.)])\s*", "", raw).strip()
        if not s:
            continue
        m = re.match(r"^(.*?)(?:\s+[-–—]\s+|\s*:\s+|\s*\()(.*?)\)?$", s)
        name, note = (m.group(1), m.group(2)) if m and m.group(1).strip() else (s, "")
        out.append({"name": name.strip()[:60], "note": note.strip()[:120]})
    return out[:12]


def new_trip(name, locations, vibe, plan, source):
    t = {"id": uuid.uuid4().hex[:8], "name": (name or "My trip").strip()[:60], "vibe": vibe, "locations": locations,
         "plan": plan, "source": source, "checked": {}, "created": time.time()}
    return save(t)


def clean_plan(plan, locations):
    """Make Claude's answer safe to show: one entry per place, shots in arrival/detail/reaction order, 3 hooks."""
    got = plan.get("locations", [])
    fallback = template_plan(locations)["locations"]
    locs = []
    for i, want in enumerate(locations):
        src = got[i] if i < len(got) else fallback[i]
        by_kind = {s.get("kind"): s for s in src.get("shots", [])}
        shots = []
        for k, fb in zip(KINDS, fallback[i]["shots"]):
            s = by_kind.get(k) or fb
            shots.append({"kind": k, "shot": str(s.get("shot", ""))[:140], "tip": str(s.get("tip", ""))[:180],
                          "seconds": max(3, min(int(s.get("seconds") or fb["seconds"]), 15))})
        hooks = [str(h)[:200] for h in src.get("hooks", []) if str(h).strip()][:3]
        hooks += fallback[i]["hooks"][len(hooks):]
        locs.append({"name": want["name"], "shots": shots, "hooks": hooks})
    return {"locations": locs, "reminder": (plan.get("reminder") or REMINDER)[:160]}


# ---------- built-in template (works with no API key) ----------
CATS = [
    ("beach", r"beach|playa|shore|coast|sand|bay|island|isla|cove|reef|snorkel|surf",
     ("Walk toward the water with the phone low, sand in the bottom of the frame", "Start behind you, then step out so the sea opens up"),
     ("Your feet or hand in the water, or the sand texture up close", "Get close and let the light hit the water; tap to focus"),
     "the first thing you feel when you look at the water"),
    ("food", r"restaurant|cafe|café|coffee|brunch|dinner|lunch|breakfast|taco|food|eat|bakery|bistro|kitchen|cocina",
     ("Walk in through the door or up to the counter", "Hold the phone at chest height and walk slowly; no talking yet"),
     ("The first bite or the plate arriving, tight and close", "Shoot from above or at table height, near the window light"),
     "your honest first-bite reaction in a few words"),
    ("stay", r"hotel|airbnb|villa|resort|hostel|stay|room|cabin|casita|suite",
     ("Open the door and reveal the room in one slow move", "Start on the door handle, then push in; keep it steady"),
     ("One detail that sells it: the view, the bed, the shower, the tiles", "Get close and move slowly across it"),
     "what surprised you about this place, good or bad"),
    ("water", r"pool|cenote|spa|hot spring|lagoon|waterfall|river",
     ("The first look at the water as you walk up", "Walk in slowly so the water appears at the end of the clip"),
     ("Light on the water, or your toes going in", "Get low, close to the surface; 0.5x if it is huge"),
     "how the water feels, in one line"),
    ("nature", r"hike|trail|mountain|jungle|park|volcano|viewpoint|lookout|mirador|garden|forest|canyon",
     ("The trail opening up to the view", "Walk the last few steps with the phone low, then tilt up to the view"),
     ("A leaf, rock, flower or your boots on the path", "Fill the frame with texture and keep the background soft"),
     "how it feels to stand here after getting here"),
    ("sunset", r"sunset|sunrise|golden hour|amanecer|atardecer",
     ("The sky with something in front of it: a palm, a person, a boat", "Put the horizon low and lock exposure on the sky"),
     ("The light on your skin, a glass or the water", "Shoot toward the sun with the subject in front"),
     "what you're grateful for right now"),
    ("boat", r"boat|catamaran|yacht|ferry|sail|kayak|paddle|lancha",
     ("Stepping on board, or pulling away from the dock", "Film the dock getting smaller behind you"),
     ("Water rushing past the side, or your hand trailing in it", "Hold on tight and keep the horizon level"),
     "where you are and how it feels out here"),
    ("night", r"bar|club|rooftop|nightlife|party|cocktail|mezcal|speakeasy",
     ("Walking in, the lights and the people as you arrive", "Keep moving slowly; lights look best in motion"),
     ("The drink being made or the first clink", "Get close to the light source so it isn't grainy"),
     "the vibe in a few words"),
    ("market", r"market|mercado|shop|boutique|bazaar|street food",
     ("Walking into the busiest part of the market", "Phone at chest height, slow steps, let people pass"),
     ("Colors up close: fruit, fabric, a vendor's hands", "Ask first, then get close to the color"),
     "the one thing you'd come back here for"),
    ("city", r"street|old town|downtown|square|plaza|zocalo|neighborhood|city|centro|museum|church|cathedral|ruins|town",
     ("Turning the corner onto the street or square", "Start on a wall or doorway, then step out to reveal it"),
     ("A door, tile, sign or texture that only exists here", "Get close and centered; hold it still"),
     "what this place feels like in one line"),
    ("travel", r"airport|flight|plane|train|bus|drive|road trip|arrival|terminal",
     ("Out the window as you leave or land", "Rest the phone on the window ledge to keep it steady"),
     ("Your boarding pass, passport or bag in your hands", "Shoot close, in natural light from the window"),
     "where you're going and why"),
]
DEFAULT_CAT = ("place", "",
               ("Walk in and let the place appear in front of you", "Start on something close, then step forward to reveal it"),
               ("One close-up that only exists here", "Get close, hold still for a few seconds"),
               "how this place feels, in one line")


def _cat(name, note):
    s = f"{name} {note}".lower()
    for c in CATS:
        if re.search(c[1], s):
            return c
    return DEFAULT_CAT


def template_plan(locations):
    locs = []
    for l in locations:
        name = l["name"]
        _, _, arr, det, react = _cat(name, l.get("note", ""))
        locs.append({"name": name, "shots": [
            {"kind": "arrival", "shot": arr[0], "tip": arr[1], "seconds": 6},
            {"kind": "detail", "shot": det[0], "tip": det[1], "seconds": 4},
            {"kind": "reaction", "shot": f"Say to camera: {react}", "tip": "Arm's length, face the light, one take, no redo",
             "seconds": 6},
        ], "hooks": [
            f"I almost skipped {name}. I'm so glad I didn't.",
            f"Don't do {name} like everyone else. Do this instead: [your tip].",
            f"{name} cost me [price] and this is what I got.",
        ]})
    return {"locations": locs, "reminder": REMINDER}


# ---------- text copy ----------
def as_text(t):
    out = [f"{t['name']} · shot list", t["plan"].get("reminder") or REMINDER, ""]
    chk = t.get("checked", {})
    for i, l in enumerate(t["plan"]["locations"]):
        out.append(f"{i + 1}. {l['name'].upper()}")
        for j, s in enumerate(l["shots"]):
            box = "☑" if chk.get(f"{i}-{j}") else "☐"
            out.append(f"{box} {s['kind'].capitalize()} ({s['seconds']}s): {s['shot']}")
            out.append(f"    {s['tip']}")
        out.append("Hooks:")
        out += [f"  “{h}”" for h in l["hooks"]]
        out.append("")
    return "\n".join(out).rstrip() + "\n"


# ---------- phone cards ----------
CW, CH = 1179, 2556          # iPhone 15/16 Pro lock screen
TOP, BOTTOM, MX = 860, 2330, 92   # keep clear of the clock and the flashlight/camera buttons
COL = {"bg0": (6, 18, 28), "bg1": (11, 38, 52), "text": (240, 246, 248), "muted": (150, 176, 188),
       "arrival": (98, 232, 196), "detail": (255, 111, 97), "reaction": (0, 170, 228), "seafoam": (98, 232, 196),
       "coral": (255, 111, 97)}


def _font(name, size):
    from PIL import ImageFont
    return ImageFont.truetype(str(FONTS / name), int(size))


def _wrap(draw, text, font, width):
    words, lines, cur = text.split(), [], ""
    for w in words:
        test = f"{cur} {w}".strip()
        if draw.textlength(test, font=font) <= width or not cur:
            cur = test
        else:
            lines.append(cur); cur = w
    if cur:
        lines.append(cur)
    return lines


@lru_cache(maxsize=1)
def _background():
    import numpy as np
    from PIL import Image
    y = np.linspace(0, 1, CH)[:, None]
    x = np.linspace(0, 1, CW)[None, :]
    base = np.zeros((CH, CW, 3), np.float32)
    for c in range(3):
        base[..., c] = COL["bg0"][c] + (COL["bg1"][c] - COL["bg0"][c]) * np.sin(np.pi * y) ** 1.5
    for (cx, cy, r, col, a) in ((0.92, 0.18, 0.55, COL["coral"], 0.20), (0.08, 0.92, 0.65, COL["seafoam"], 0.16),
                                (0.5, 0.55, 0.9, COL["reaction"], 0.06)):
        d = np.sqrt(((x - cx) * CW / CH) ** 2 + (y - cy) ** 2) / r
        g = np.clip(1 - d, 0, 1) ** 2 * a
        for c in range(3):
            base[..., c] = base[..., c] * (1 - g) + col[c] * g
    return Image.fromarray(base.clip(0, 255).astype("uint8"), "RGB")


def _layout(draw, t, i, s):
    """Return a list of draw ops and the total height at scale s."""
    l = t["plan"]["locations"][i]
    n = len(t["plan"]["locations"])
    W = CW - 2 * MX
    ops, y = [], 0
    f_kick = _font("Inter-SemiBold.otf", 34 * s)
    ops.append(("text", (0, y), f"{t['name'].upper()}  ·  PLACE {i + 1} OF {n}", f_kick, COL["seafoam"], 4))
    y += 34 * s + 26 * s
    f_name = _font("BebasNeue-Regular.ttf", 156 * s)
    for line in _wrap(draw, l["name"].upper(), f_name, W)[:2]:
        ops.append(("text", (0, y), line, f_name, COL["text"], 2)); y += 140 * s
    y += 34 * s
    f_sub = _font("Inter-SemiBold.otf", 38 * s)
    ops.append(("text", (0, y), "3 clips  ·  2 minutes  ·  then phone away", f_sub, COL["coral"], 0))
    y += 38 * s + 58 * s
    f_kind = _font("Inter-Bold.otf", 30 * s)
    f_shot = _font("Inter-SemiBold.otf", 48 * s)
    f_tip = _font("Inter-SemiBold.otf", 35 * s)
    box = 50 * s
    tx = box + 30 * s
    for j, sh in enumerate(l["shots"]):
        done = bool(t.get("checked", {}).get(f"{i}-{j}"))
        ops.append(("box", (0, y + 4 * s), box, COL[sh["kind"]], done))
        ops.append(("text", (tx, y), f"{sh['kind'].upper()}  ·  {sh['seconds']}S", f_kind, COL[sh["kind"]], 4))
        y += 30 * s + 16 * s
        for line in _wrap(draw, sh["shot"], f_shot, W - tx):
            ops.append(("text", (tx, y), line, f_shot, COL["text"], 0)); y += 60 * s
        y += 6 * s
        for line in _wrap(draw, sh["tip"], f_tip, W - tx):
            ops.append(("text", (tx, y), line, f_tip, COL["muted"], 0)); y += 46 * s
        y += 46 * s
    y += 6 * s
    ops.append(("rule", (0, y), W)); y += 44 * s
    ops.append(("text", (0, y), "HOOKS", f_kind, COL["seafoam"], 6)); y += 30 * s + 20 * s
    f_hook = _font("Inter-SemiBoldItalic.otf", 40 * s)
    for h in l["hooks"]:
        lines = _wrap(draw, f"“{h}”", f_hook, W)
        for line in lines:
            ops.append(("text", (0, y), line, f_hook, COL["text"], 0)); y += 52 * s
        y += 22 * s
    return ops, y


def render_card(t, i):
    from PIL import Image, ImageDraw
    img = _background().copy()
    draw = ImageDraw.Draw(img)
    s = 1.0
    while True:
        ops, h = _layout(draw, t, i, s)
        if h <= BOTTOM - TOP or s < 0.6:
            break
        s -= 0.04
    oy = TOP
    for op in ops:
        kind = op[0]
        if kind == "text":
            _, (x, y), text, font, col, spacing = op
            if spacing:
                cx = MX + x
                for ch in text:
                    draw.text((cx, oy + y), ch, font=font, fill=col)
                    cx += draw.textlength(ch, font=font) + spacing
            else:
                draw.text((MX + x, oy + y), text, font=font, fill=col)
        elif kind == "box":
            _, (x, y), size, col, done = op
            r = (MX + x, oy + y, MX + x + size, oy + y + size)
            draw.rounded_rectangle(r, radius=size * 0.3, outline=col, width=max(3, int(size / 12)))
            if done:
                draw.line((r[0] + size * .24, r[1] + size * .52, r[0] + size * .43, r[1] + size * .72, r[0] + size * .78,
                           r[1] + size * .3), fill=col, width=max(4, int(size / 9)), joint="curve")
        elif kind == "rule":
            _, (x, y), w = op
            draw.line((MX + x, oy + y, MX + x + w, oy + y), fill=(255, 255, 255, 40), width=2)
    conch = ROOT / "ui" / "public" / "brand" / "conch.png"
    if conch.exists():
        c = Image.open(conch).convert("RGBA")
        c.thumbnail((96, 96))
        img.paste(c, ((CW - c.width) // 2, CH - 210), c)
    return img


def _slug(s):
    return re.sub(r"\s+", " ", re.sub(r"[^\w -]+", " ", s)).strip()[:50] or "Trip"


def send_to_phone(t):
    """Write one PNG per place + a text copy. Returns where they went."""
    name = _slug(t["name"])
    dirs = [CARDS_DIR / name]
    if ICLOUD.exists():
        dirs.append(ICLOUD / "Cole Curates" / "Shot lists" / name)
    files = []
    for d in dirs:
        if d.exists():
            shutil.rmtree(d)
        d.mkdir(parents=True, exist_ok=True)
    for i, l in enumerate(t["plan"]["locations"]):
        img = render_card(t, i)
        fname = f"{i + 1:02d} {_slug(l['name'])}.png"
        for d in dirs:
            img.save(d / fname)
        files.append(fname)
    for d in dirs:
        (d / f"{name} shot list.txt").write_text(as_text(t))
    return {"folder": str(dirs[-1]), "icloud": len(dirs) > 1, "files": files}
