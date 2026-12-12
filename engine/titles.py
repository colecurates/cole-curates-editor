"""On-screen titles: the hook at the start of the video, in three looks.

- clean: one font, the v0.5 look
- mixed: every key word in its own font (bold sans, serif italic, script), words pop in one by one
- flap:  a split-flap departures board; each tile flips through letters and lands on the title

Everything is drawn by libass, so the export needs nothing extra. The preview (ui Preview.tsx) mirrors
the same layout and the same deterministic flip sequence (h32 below), so what you see is what exports.
Put *stars* around words in the headline to choose which words get the fancy fonts.
"""
import re
from PIL import ImageFont

from .config import FONTS, W

TITLE_STYLES = ("clean", "mixed", "flap")

FONT_FILES = {
    "TikTok Sans Medium": "TikTokSans-Medium.ttf", "TikTok Sans SemiBold": "TikTokSans-SemiBold.ttf",
    "TikTok Sans Bold": "TikTokSans-Bold.ttf", "TikTok Sans Black": "TikTokSans-Black.ttf",
    "TikTok Sans Bold Slant": "TikTokSans-BoldSlant.ttf",
    "Instrument Serif": "InstrumentSerif-Italic.ttf", "Pacifico": "Pacifico-Regular.ttf",
}
# libass sizes text so that ascender + descender = Fontsize, so a font's letters are Fontsize / R pixels per em.
# Measured against libass (TikTok Sans 1.37). The preview divides by the same numbers.
FONT_R = {"Instrument Serif": 1.285, "Pacifico": 1.943, "Bebas Neue": 1.2}


def font_r(name):
    return FONT_R.get(name, 1.37)


_fonts = {}


def _font(name, em):
    key = (name, int(round(em)))
    if key not in _fonts:
        try:
            _fonts[key] = ImageFont.truetype(str(FONTS / FONT_FILES.get(name, "TikTokSans-SemiBold.ttf")), max(1, key[1]))
        except OSError:
            _fonts[key] = None
    return _fonts[key]


def measure(text, name, fs):
    """Width in frame pixels of text drawn by libass with Fontsize fs."""
    f = _font(name, fs / font_r(name))
    return f.getlength(text) if f else len(text) * fs * 0.42


def plain(text):
    return re.sub(r"\*", "", text or "").replace("{", "(").replace("}", ")")


def wrap(text, font_name, size, max_w=W - 140):
    """Break text into balanced lines that fit max_w pixels (libass is told not to wrap on its own)."""
    text = plain(text)
    out = []
    for para in text.split("\n"):
        lines, cur = [], ""
        for w_ in para.split():
            trial = (cur + " " + w_).strip()
            if cur and measure(trial, font_name, size) > max_w:
                lines.append(cur)
                cur = w_
            else:
                cur = trial
        if cur:
            lines.append(cur)
        # two lines with a lonely last word: move one word down
        if len(lines) == 2 and len(lines[1].split()) == 1 and len(lines[0].split()) > 2:
            a = lines[0].split()
            lines = [" ".join(a[:-1]), a[-1] + " " + lines[1]]
        out.extend(lines)
    return r"\N".join(out)


def ass_color(hexstr, alpha=0):
    h = hexstr.lstrip("#")
    return f"&H{alpha:02X}{h[4:6]}{h[2:4]}{h[0:2]}".upper()


def ts(t):
    t = max(t, 0)
    return f"{int(t // 3600)}:{int(t % 3600 // 60):02d}:{t % 60:05.2f}"


# ---------- mixed fonts ----------

MIX_ROLES = {  # role: (font, size in em relative to the base word)
    "base": ("TikTok Sans Black", 1.0),   # base em = hook size x MIX_SCALE
    "serif": ("Instrument Serif", 1.3),
    "script": ("Pacifico", 1.02),
}
MIX_SCALE = 1.18  # mixed titles read best a little bigger than a clean one
STOP = set("a an and the of to in on at for with my your our i me you we it is was be are so how what why "
           "this that from got get just like by or as up out off all".split())
SERIF_FIRST = re.compile(r"^(free|budget|cheap|best|secret|never|only|hack|hacks|broke|paid|zero|first|real|"
                         r"\$?\d[\d,.]*k?%?|\$\S+)$", re.I)


def mixed_roles(text):
    """[(word, role)]: *starred* words alternate serif / script; otherwise pick two emphasis words."""
    raw = (text or "").replace("\n", " ")
    if "*" in raw:
        out, k = [], 0
        for i, part in enumerate(re.split(r"\*", raw)):
            ws = part.split()
            if i % 2 and ws:
                role = ("serif", "script")[k % 2]
                k += 1
                out += [(w, role) for w in ws]
            else:
                out += [(w, "base") for w in ws]
        return out
    words = raw.split()
    core = [re.sub(r"[^\w$%']", "", w).lower() for w in words]
    roles = ["base"] * len(words)
    # a proper-noun run at the end ("Puerto Vallarta") becomes the script phrase
    content = [i for i, c in enumerate(core) if c and c not in STOP and len(c) >= 3]
    if content:
        j = content[-1]
        roles[j] = "script"
        k = j - 1
        while k >= 0 and words[k][:1].isupper() and words[j][:1].isupper() and core[k] not in STOP:
            roles[k] = "script"
            k -= 1
    pick = [i for i in content if roles[i] == "base" and SERIF_FIRST.match(core[i])]
    if not pick:
        rest = [i for i in content if roles[i] == "base" and i > 0]
        pick = sorted(rest, key=lambda i: -len(core[i]))[:1]
    for i in pick[:1]:
        roles[i] = "serif"
    return list(zip(words, roles))


def mixed_layout(text, hs, max_w=W - 120):
    """Lines of [(word, font, fs, role)], word sizes in libass Fontsize units, for a base size hs."""
    base_em = hs * MIX_SCALE / font_r("TikTok Sans Black")
    items = []
    for w, role in mixed_roles((text or "").replace("{", "(").replace("}", ")")):
        font, k = MIX_ROLES[role]
        items.append((w, font, int(round(base_em * k * font_r(font))), role))
    lines, cur, cw = [], [], 0.0
    sp = measure(" ", "TikTok Sans Black", hs * MIX_SCALE)
    for it in items:
        ww = measure(it[0], it[1], it[2])
        if cur and cw + sp + ww > max_w:
            lines.append(cur)
            cur, cw = [], 0.0
        cw += (sp if cur else 0) + ww
        cur.append(it)
    if cur:
        lines.append(cur)
    return lines


def _line_h(line):
    # visual height: script and serif sit taller, but their Fontsize overstates it
    return max(fs / font_r(f) for _, f, fs, _ in line) * 1.08


def mixed_events(hook, S, hd, top):
    lines = mixed_layout(hook["text"], S["hook_size"])
    ev, y, k = [], top, 0
    accent = ass_color(S.get("kicker_color", "#62E8C4"))
    white = ass_color(S.get("hook_color", "#FFFFFF"))
    for line in lines:
        parts = []
        for w, font, fs, role in line:
            a0 = int(100 + 85 * k)
            col = accent if role == "script" else white
            ital = r"\i1" if role == "serif" else r"\i0"
            parts.append(r"{\fn%s\fs%d%s\c%s\alpha&HFF&\t(%d,%d,\alpha&H00&)}%s"
                         % (font, fs, ital, col, a0, a0 + 140, w))
            k += 1
        txt = " ".join(parts)
        ev.append(r"Dialogue: 3,%s,%s,Hook,,0,0,0,,{\an8\pos(%d,%d)\fad(0,250)\blur0.4\fscx92\fscy92\t(0,260,\fscx100\fscy100)}%s"
                  % (ts(0), ts(hd), W // 2, int(y), txt))
        y += _line_h(line)
    return ev, y


# ---------- split-flap board ----------

FLAP_CHARS = "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789"
FLAP_STEP = 0.07
FLAP_MAXC = 16
M32 = 0xFFFFFFFF


def h32(x):
    """Tiny integer hash; Preview.tsx has the same one so the preview flips the same letters."""
    x &= M32
    x = ((x ^ 61) ^ (x >> 16)) & M32
    x = (x * 9) & M32
    x ^= x >> 4
    x = (x * 0x27D4EB2D) & M32
    x ^= x >> 15
    return x


def flap_lines(text):
    words = plain(text).upper().split()
    lines, cur = [], ""
    for w in words:
        while len(w) > FLAP_MAXC:
            if cur:
                lines.append(cur)
                cur = ""
            lines.append(w[:FLAP_MAXC])
            w = w[FLAP_MAXC:]
        if cur and len(cur) + 1 + len(w) > FLAP_MAXC:
            lines.append(cur)
            cur = w
        else:
            cur = (cur + " " + w).strip()
    if cur:
        lines.append(cur)
    return lines[:4]


def flap_board(text, top):
    """Tiles [{x, y, w, h, ch, t0, land}] for the board, centred, starting at y = top."""
    lines = flap_lines(text)
    if not lines:
        return [], top
    ncol = max(len(l) for l in lines)
    gap = 6
    tw = min(84.0, (W - 120 - gap * (ncol - 1)) / ncol)
    th = round(tw * 1.42)
    x0 = (W - (ncol * tw + (ncol - 1) * gap)) / 2
    tiles, i = [], 0
    for r, line in enumerate(lines):
        pad = (ncol - len(line)) // 2
        row = " " * pad + line + " " * (ncol - len(line) - pad)
        for c, ch in enumerate(row):
            land = 0.35 + 0.05 * c + 0.12 * r + (h32(i * 31 + 7) % 1000) / 1000 * 0.3
            tiles.append({"x": x0 + c * (tw + gap), "y": top + r * (th + gap), "w": tw, "h": th, "ch": ch,
                          "t0": 0.03 * c + 0.05 * r, "land": land, "i": i})
            i += 1
    return tiles, top + len(lines) * (th + gap)


def flap_char(i, t, land, ch):
    """The letter tile i shows at time t (seconds since the title started)."""
    if ch == " " or t >= land:
        return ch
    k = int(t / FLAP_STEP)
    return FLAP_CHARS[h32(i * 7919 + k * 104729 + 1) % len(FLAP_CHARS)]


def _rrect(w, h, r, top=True, bottom=True):
    rt, rb = (r if top else 0), (r if bottom else 0)
    return (f"m {rt} 0 l {w - rt} 0 b {w} 0 {w} 0 {w} {rt} l {w} {h - rb} b {w} {h} {w} {h} {w - rb} {h} "
            f"l {rb} {h} b 0 {h} 0 {h} 0 {h - rb} l 0 {rt} b 0 0 0 0 {rt} 0")


def flap_events(hook, S, hd, top):
    tiles, bottom = flap_board(hook["text"], top)
    ev = []
    text_col = ass_color(S.get("hook_color", "#FFFFFF"))
    for tl in tiles:
        x, y, w, h = tl["x"], tl["y"], round(tl["w"]), tl["h"]
        r = max(4, round(w * 0.12))
        half = h // 2
        t0 = tl["t0"]
        fade = r"\fad(120,250)"
        # two flaps (lighter top half, darker bottom half) and the seam between them
        ev.append(r"Dialogue: 3,%s,%s,Flap,,0,0,0,,{\an7\pos(%.1f,%.1f)%s\1c&H38302B&\shad3\4a&H70&\p1}%s"
                  % (ts(t0), ts(hd), x, y, fade, _rrect(w, half, r, True, False)))
        ev.append(r"Dialogue: 3,%s,%s,Flap,,0,0,0,,{\an7\pos(%.1f,%.1f)%s\1c&H241E1A&\shad3\4a&H70&\p1}%s"
                  % (ts(t0), ts(hd), x, y + half, fade, _rrect(w, h - half, r, False, True)))
        ev.append(r"Dialogue: 4,%s,%s,Flap,,0,0,0,,{\an7\pos(%.1f,%.1f)%s\1c&H000000&\1a&H50&\shad0\p1}m 0 0 l %d 0 l %d 2 l 0 2"
                  % (ts(t0), ts(hd), x, y + half - 1, fade, w, w))
        fs = int(round(h * 0.62 * font_r("TikTok Sans Bold")))
        cx, cy = x + w / 2, y + h / 2 + h * 0.02
        if tl["ch"] == " ":
            continue
        k = int(t0 / FLAP_STEP) + 1
        t = k * FLAP_STEP
        while t < tl["land"]:
            ch = flap_char(tl["i"], t, tl["land"], tl["ch"])
            ev.append(r"Dialogue: 5,%s,%s,FlapChar,,0,0,0,,{\an5\pos(%.1f,%.1f)\fs%d\c%s\fscy25\t(0,45,\fscy100)}%s"
                      % (ts(t), ts(min(t + FLAP_STEP, tl["land"])), cx, cy, fs, text_col, ch))
            k += 1
            t = k * FLAP_STEP
        ev.append(r"Dialogue: 5,%s,%s,FlapChar,,0,0,0,,{\an5\pos(%.1f,%.1f)\fs%d\c%s\fad(0,250)\fscy25\t(0,60,\fscy100)}%s"
                  % (ts(tl["land"]), ts(hd), cx, cy, fs, text_col, tl["ch"].replace("\\", "")))
    return ev, bottom


# ---------- all looks ----------

def title_styles_ass(S):
    """Extra [V4+ Styles] lines the titles use."""
    return (f"Style: Flap,TikTok Sans Bold,40,&H00FFFFFF,&H00FFFFFF,&H00000000,&H9C000000,0,0,0,0,100,100,0,0,1,0,0,7,0,0,0,1\n"
            f"Style: FlapChar,TikTok Sans Bold,60,&H00FFFFFF,&H00FFFFFF,&H00000000,&H00000000,0,0,0,0,100,100,0,0,1,0,0,5,0,0,0,1\n")


BEHIND_FADE = 0.18


def behind_start(hook, S):
    """When Cole "walks in front" of the title. The title lands in front of her first so it can be read,
    then her cut-out fades in over it. Mirrored in ui Titles.tsx behindStart()."""
    if not (hook or {}).get("text"):
        return 0.0
    hd = float(hook.get("dur", 4.0))
    look = hook.get("style") if hook.get("style") in TITLE_STYLES else "clean"
    if look == "mixed":
        n = sum(len(line) for line in mixed_layout(hook["text"], S["hook_size"]))
        t = (100 + 85 * max(n - 1, 0) + 140) / 1000 + 0.35
    elif look == "flap":
        lands = [tl["land"] for tl in flap_board(hook["text"], 0)[0] if tl["ch"] != " "]
        t = (max(lands) if lands else 0.6) + 0.3
    else:
        t = 0.6
    return round(max(0.0, min(t, hd - 0.6)), 2)


def title_events(hook, S):
    """Dialogue lines for the kicker + headline, whichever look is chosen."""
    if not (hook or {}).get("text"):
        return []
    hd = float(hook.get("dur", 4.0))
    look = hook.get("style") if hook.get("style") in TITLE_STYLES else "clean"
    ev = []
    top = S["hook_y"]
    if hook.get("kicker"):
        kick = wrap(hook["kicker"], S["kicker_font"], S["kicker_size"])
        ev.append(r"Dialogue: 3,%s,%s,Kicker,,0,0,0,,{\fad(150,250)\blur0.4}%s" % (ts(0), ts(hd), kick))
        top += int(round((kick.count(r"\N") + 1) * S["kicker_size"] / font_r(S["kicker_font"]) * 1.25)) + 14
    if look == "mixed":
        ev += mixed_events(hook, S, hd, top)[0]
    elif look == "flap":
        ev += flap_events(hook, S, hd, top + 6)[0]
    else:
        ev.append(r"Dialogue: 3,%s,%s,Hook,,0,0,%d,,{\fad(150,250)\blur0.4}%s"
                  % (ts(0), ts(hd), top, wrap(hook["text"], S["hook_font"], S["hook_size"])))
    return ev
