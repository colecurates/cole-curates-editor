"""Photo and screenshot cards: a picture that shows up beside Cole's head while she talks about it
(a passport, a host listing, a backpack). Two looks:
- framed: rounded photo in a white/chrome/seafoam frame, slightly tilted, slides in (screenshots, scenery)
- cut-out: the object itself on no background, pops in (products, props), like Cole's own gift-guide edit
Rendered once with Pillow, then animated in ffmpeg."""
from pathlib import Path
from PIL import Image, ImageDraw, ImageFilter, ImageOps

from .config import W

FRAMES = ("white", "chrome", "seafoam", "none", "cutout")
SIDES = ("right", "left", "center")
ANIMS = ("slide", "pop")
CARD_DEFAULTS = {"side": "right", "y": 560, "width": 440, "dur": 3.2, "frame": "white", "tilt": None, "anim": None,
                 "motion": "float"}
CUTOUT_DEFAULTS = {"y": 520, "width": 360, "frame": "cutout", "anim": "pop", "tilt": 0.0}
MAX_H = 640          # keep cards above the caption line
PAD = 48             # room for the shadow around the card
BORDER = {"white": 10, "chrome": 12, "seafoam": 9, "none": 0}


def card_defaults(card):
    base = dict(CARD_DEFAULTS)
    if card.get("frame") == "cutout":
        base.update(y=CUTOUT_DEFAULTS["y"], width=CUTOUT_DEFAULTS["width"])
    c = {**base, **{k: v for k, v in card.items() if v is not None or k not in base}}
    if c.get("tilt") is None:
        c["tilt"] = 0.0 if c["frame"] == "cutout" else {"right": 3.0, "left": -3.0, "center": 0.0}.get(c["side"], 0.0)
    if not c.get("anim"):
        c["anim"] = "pop" if c["frame"] == "cutout" else "slide"
    return c


def _rounded_mask(size, radius):
    m = Image.new("L", size, 0)
    ImageDraw.Draw(m).rounded_rectangle([0, 0, size[0] - 1, size[1] - 1], radius=radius, fill=255)
    return m


def _chrome(size):
    """Vertical brushed-metal gradient for the chrome frame."""
    stops = [(0.0, (246, 248, 251)), (0.22, (150, 160, 172)), (0.45, (236, 240, 244)),
             (0.62, (92, 102, 116)), (0.8, (214, 221, 228)), (1.0, (120, 130, 142))]
    g = Image.new("RGB", (1, size[1]))
    for y in range(size[1]):
        f = y / max(size[1] - 1, 1)
        for (a, ca), (b, cb) in zip(stops, stops[1:]):
            if a <= f <= b:
                k = (f - a) / (b - a)
                g.putpixel((0, y), tuple(int(ca[i] + (cb[i] - ca[i]) * k) for i in range(3)))
                break
    return g.resize(size)


def render_cutout(img, dst, width, tilt=0.0):
    """The object alone (transparent background) with a soft shadow that follows its shape."""
    bbox = img.getchannel("A").point(lambda a: 255 if a > 8 else 0).getbbox()
    if bbox:
        img = img.crop(bbox)
    # size = the longest side, so a tall map pin and a wide plane read about the same size on screen
    if img.width >= img.height:
        w = int(width)
        h = int(img.height * w / img.width)
    else:
        h = int(width)
        w = int(img.width * h / img.height)
    if h > MAX_H:
        h = MAX_H
        w = int(img.width * h / img.height)
    img = img.resize((max(w, 1), max(h, 1)), Image.LANCZOS)
    canvas = Image.new("RGBA", (w + 2 * PAD, h + 2 * PAD), (0, 0, 0, 0))
    sh = Image.new("L", canvas.size, 0)
    sh.paste(img.getchannel("A").point(lambda a: int(a * 0.45)), (PAD, PAD + 10))
    shadow = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    shadow.putalpha(sh.filter(ImageFilter.GaussianBlur(14)))
    canvas = Image.alpha_composite(canvas, shadow)
    canvas.alpha_composite(img, (PAD, PAD))
    if tilt:
        canvas = canvas.rotate(-float(tilt), resample=Image.BICUBIC, expand=True)
    canvas.save(dst)
    return canvas.size


def render_card(src, dst, width=440, frame="white", tilt=0.0):
    """Write the finished card PNG (with shadow padding) to dst and return its (w, h)."""
    img = ImageOps.exif_transpose(Image.open(src)).convert("RGBA")
    if frame == "cutout":
        return render_cutout(img, dst, width, tilt)
    b = BORDER.get(frame, 10)
    inner_w = int(width) - 2 * b
    inner_h = int(img.height * inner_w / img.width)
    if inner_h + 2 * b > MAX_H:  # tall screenshots: fit height instead
        inner_h = MAX_H - 2 * b
        inner_w = int(img.width * inner_h / img.height)
    img = img.resize((max(inner_w, 1), max(inner_h, 1)), Image.LANCZOS)
    cw, ch = inner_w + 2 * b, inner_h + 2 * b
    radius = 30

    card = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))
    if frame == "chrome":
        fill = _chrome((cw, ch)).convert("RGBA")
    elif frame == "seafoam":
        fill = Image.new("RGBA", (cw, ch), (98, 232, 196, 255))
    else:
        fill = Image.new("RGBA", (cw, ch), (255, 255, 255, 255))
    if b:
        card.paste(fill, (0, 0), _rounded_mask((cw, ch), radius))
    photo_mask = _rounded_mask((inner_w, inner_h), max(radius - b, 8))
    card.paste(img, (b, b), photo_mask)

    canvas = Image.new("RGBA", (cw + 2 * PAD, ch + 2 * PAD), (0, 0, 0, 0))
    shadow = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    sm = Image.new("L", canvas.size, 0)
    ImageDraw.Draw(sm).rounded_rectangle([PAD, PAD + 14, PAD + cw, PAD + ch + 14], radius=radius, fill=120)
    shadow.putalpha(sm.filter(ImageFilter.GaussianBlur(18)))
    canvas = Image.alpha_composite(canvas, shadow)
    canvas.alpha_composite(card, (PAD, PAD))
    if tilt:
        canvas = canvas.rotate(-float(tilt), resample=Image.BICUBIC, expand=True)
    canvas.save(dst)
    return canvas.size


def card_xy(card, w, h):
    """Resting top-left position of a card image of size (w, h) on the 1080x1920 frame."""
    c = card_defaults(card)
    margin = 34 - PAD  # shadow padding hangs off the edge on purpose
    if c["side"] == "right":
        x = W - margin - w
    elif c["side"] == "left":
        x = margin
    else:
        x = (W - w) // 2
    y = int(c["y"]) - h // 2
    return int(x), int(max(y, -PAD))


def overlay_filters(idx, cur, out, card, w, h, st, en):
    """ffmpeg filter lines that animate card input #idx onto stream `cur`, producing `out`."""
    c = card_defaults(card)
    x, y = card_xy(c, w, h)
    if c["anim"] == "pop":
        # quick scale-up with a little overshoot (ease-out-back), gentle float, quick fade at the end
        u = f"min(1,max(0,(t-{st:.2f})/0.24))"
        sc = f"(0.45+0.55*(1+2.70158*pow({u}-1,3)+1.70158*pow({u}-1,2)))"
        cx, cy = x + w / 2, y + h / 2
        still = c.get("motion") == "still"
        # after the pop it keeps moving a little: a slow sway and bob, so it feels alive, not pasted on
        sway = "" if still else (f"pad=iw*1.12:ih*1.12:(ow-iw)/2:(oh-ih)/2:color=black@0,"
                                 f"rotate='0.05*sin(2*PI*(t-{st:.2f})/2.8)':c=none,")
        bob = "+4*sin(t*1.8)" if still else f"+9*sin(2*PI*(t-{st:.2f})/2.2)"
        return [
            # the fade must come before scale(eval=frame): newer ffmpeg refuses a size change going into fade
            f"[{idx}:v]format=rgba,fade=t=out:st={max(en - 0.2, st):.2f}:d=0.2:alpha=1,"
            f"{sway}scale=w='max(2,trunc(iw*{sc}))':h=-1:eval=frame[c{idx}]",
            f"[{cur}][c{idx}]overlay=x='{cx:.0f}-overlay_w/2':y='{cy:.0f}-overlay_h/2{bob}':"
            f"enable='between(t,{st:.2f},{en:.2f})'[{out}]",
        ]
    ease = f"pow(1-min(1,max(0,(t-{st:.2f})/0.38)),3)"
    if c["side"] == "right":
        xe, ye = f"{x}+140*{ease}", f"{y}+5*sin(t*1.6)"
    elif c["side"] == "left":
        xe, ye = f"{x}-140*{ease}", f"{y}+5*sin(t*1.6)"
    else:
        xe, ye = f"{x}", f"{y}+90*{ease}+5*sin(t*1.6)"
    return [
        f"[{idx}:v]format=rgba,fade=t=in:st={st:.2f}:d=0.3:alpha=1,"
        f"fade=t=out:st={max(en - 0.3, st):.2f}:d=0.3:alpha=1[c{idx}]",
        f"[{cur}][c{idx}]overlay=x='{xe}':y='{ye}':enable='between(t,{st:.2f},{en:.2f})'[{out}]",
    ]
