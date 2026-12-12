"""End-of-video call-to-action buttons: a "follow" pill and a comment-prompt bubble that pop in over the
last few seconds. Drawn once with Pillow (our own design, not a copy of any app's buttons), then animated
like a cut-out card (pop with a little overshoot, gentle float)."""
from PIL import Image, ImageDraw, ImageFilter, ImageFont

from .config import FONTS
from .cards import PAD

CORAL, SEAFOAM, INK = (255, 111, 97), (98, 232, 196), (17, 20, 24)
CTA_DEFAULTS = {"cta_on": False, "cta_follow": "follow for part 2", "cta_comment": "", "cta_dur": 3.4}
FOLLOW_Y, COMMENT_Y = 1270, 1420     # under the captions, above where TikTok's own buttons sit


def _font(name, px):
    return ImageFont.truetype(str(FONTS / name), px)


def _shadowed(card):
    """Card (RGBA) on a canvas with PAD room and a soft drop shadow."""
    w, h = card.size
    canvas = Image.new("RGBA", (w + 2 * PAD, h + 2 * PAD), (0, 0, 0, 0))
    sh = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    sh.paste((0, 0, 0, 110), (PAD, PAD + 10), card.getchannel("A"))
    canvas.alpha_composite(sh.filter(ImageFilter.GaussianBlur(14)))
    canvas.alpha_composite(card, (PAD, PAD))
    return canvas


def follow_pill(text, dst):
    f = _font("TikTokSans-Bold.ttf", 44)
    tw = int(f.getlength(text))
    h, dot = 104, 76
    w = 14 + dot + 22 + tw + 40
    card = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(card)
    d.rounded_rectangle([0, 0, w - 1, h - 1], radius=h // 2, fill=(255, 255, 255, 255))
    cx, cy = 14 + dot // 2, h // 2
    d.ellipse([cx - dot // 2, cy - dot // 2, cx + dot // 2, cy + dot // 2], fill=CORAL)
    t = 6
    d.rounded_rectangle([cx - 20, cy - t // 2, cx + 20, cy + t // 2], radius=3, fill="white")
    d.rounded_rectangle([cx - t // 2, cy - 20, cx + t // 2, cy + 20], radius=3, fill="white")
    d.text((14 + dot + 22, h // 2), text, font=f, fill=INK, anchor="lm")
    img = _shadowed(card)
    img.save(dst)
    return img.size


def _wrap(text, f, max_w):
    lines, cur = [], ""
    for w in text.split():
        trial = (cur + " " + w).strip()
        if cur and f.getlength(trial) > max_w:
            lines.append(cur)
            cur = w
        else:
            cur = trial
    if cur:
        lines.append(cur)
    return lines[:3]


def comment_bubble(text, dst):
    f = _font("TikTokSans-SemiBold.ttf", 40)
    lines = _wrap(text, f, 640)
    lh = 52
    icon = 64
    tw = max(int(f.getlength(l)) for l in lines)
    w = 26 + icon + 22 + tw + 34
    h = max(icon + 36, len(lines) * lh + 40)
    tail = 22
    card = Image.new("RGBA", (w, h + tail), (0, 0, 0, 0))
    d = ImageDraw.Draw(card)
    d.rounded_rectangle([0, 0, w - 1, h - 1], radius=34, fill=(255, 255, 255, 255))
    d.polygon([(46, h - 2), (90, h - 2), (40, h + tail)], fill=(255, 255, 255, 255))
    cx, cy = 26 + icon // 2, h // 2
    d.ellipse([cx - icon // 2, cy - icon // 2, cx + icon // 2, cy + icon // 2], fill=SEAFOAM)
    # a little speech bubble with three dots inside the seafoam circle
    d.rounded_rectangle([cx - 20, cy - 14, cx + 20, cy + 12], radius=9, fill="white")
    d.polygon([(cx - 10, cy + 10), (cx - 2, cy + 10), (cx - 13, cy + 19)], fill="white")
    for k in (-10, 0, 10):
        d.ellipse([cx + k - 3, cy - 4, cx + k + 3, cy + 2], fill=SEAFOAM)
    y0 = (h - len(lines) * lh) // 2 + lh // 2
    for i, l in enumerate(lines):
        d.text((26 + icon + 22, y0 + i * lh), l, font=f, fill=INK, anchor="lm")
    img = _shadowed(card)
    img.save(dst)
    return img.size


def positions(style):
    """(follow y, comment y): the buttons go below the caption line, or above it when captions sit low,
    so a caption word never lands on a button. Mirrored in ui Preview.tsx ctaYs()."""
    cy = float(style.get("caption_y", 1010))
    if cy <= 1150:
        fy = max(FOLLOW_Y, cy + 200)
        return int(fy), int(fy + 160)
    return int(cy - 360), int(cy - 200)


def items(style, total, work):
    """[(png, w, h, card-like dict, start, end)] for the render, empty when switched off."""
    s = {**CTA_DEFAULTS, **{k: v for k, v in style.items() if k.startswith("cta_")}}
    if not s.get("cta_on") or total < 6:
        return []
    out = []
    fy, cy = positions(style)
    dur = float(s.get("cta_dur") or 3.4)
    en = total - 0.12
    if (s.get("cta_follow") or "").strip():
        png = work / "cta_follow.png"
        w, h = follow_pill(s["cta_follow"].strip(), png)
        out.append((png, w, h, {"frame": "cutout", "anim": "pop", "side": "center", "y": fy}, en - dur, en))
    if (s.get("cta_comment") or "").strip():
        png = work / "cta_comment.png"
        w, h = comment_bubble(s["cta_comment"].strip(), png)
        out.append((png, w, h, {"frame": "cutout", "anim": "pop", "side": "center", "y": cy},
                    en - dur + 0.6, en))
    return out
