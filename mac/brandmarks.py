"""Silver brand marks for the app chrome: a metallic conch shell logo, 3D chrome "Cole Curates" lettering,
and the Mac app icon. Fully procedural (shapes + fonts -> height map -> polished-silver shading), so every
pixel is ours. Run from the repo root:  .venv/bin/python mac/brandmarks.py
"""
import math
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parent.parent
FONTS = ROOT / "assets" / "fonts"
OUT = ROOT / "ui" / "public" / "brand"


# ---------------- shading ----------------
def height_from_mask(mask, power=0.5, blur=1.5):
    d = cv2.distanceTransform((mask > 0).astype(np.uint8), cv2.DIST_L2, 5)
    if d.max() > 0:
        d = d / d.max()
    h = d ** power
    return cv2.GaussianBlur(h, (0, 0), blur)


def silver(mask, height, depth=70.0, rim_px=3):
    """Polished silver: bright studio sky, a dark horizon band, soft grey floor, hot highlights, dark rim."""
    gy, gx = np.gradient(height * depth)
    n = np.dstack([-gx, -gy, np.ones_like(height)])
    n /= np.linalg.norm(n, axis=2, keepdims=True)
    V = np.array([0, 0, 1.0])
    R = 2 * n[..., 2:3] * n - V
    ry, rx = R[..., 1], R[..., 0]
    # environment lookup by reflected direction (y down in image space)
    t = np.clip(ry, -1, 1)
    sky = 238 + 17 * np.clip(-t, 0, 1)
    horizon = np.exp(-((t - 0.18) ** 2) / 0.05)            # soft dark band just below the horizon
    floor = 150 - 40 * np.clip(t, 0, 1)
    env = np.where(t < 0.05, sky, floor) - 85 * horizon
    env += 10 * np.sin(rx * 5.0)                            # soft studio panels left/right
    # fresnel-ish darkening toward the silhouette edge
    edge = 1 - n[..., 2]
    col = env * (1 - 0.35 * edge) + 18
    # key light highlight
    L = np.array([-0.45, -0.65, 0.62]); L /= np.linalg.norm(L)
    spec = np.clip((R * L).sum(2), 0, 1) ** 40
    col += 255 * spec
    col = np.clip(col, 0, 255)
    # dark crisp rim like the reference lettering
    m8 = (mask > 0).astype(np.uint8)
    inner = cv2.erode(m8, np.ones((rim_px * 2 + 1, rim_px * 2 + 1), np.uint8))
    rim = (m8 - inner).astype(bool)
    col[rim] = col[rim] * 0.45
    rgb = np.dstack([col * 0.97, col * 0.985, col]).astype(np.uint8)  # a hair cool, like real chrome
    a = cv2.GaussianBlur(m8 * 255, (0, 0), 0.8)
    return Image.fromarray(np.dstack([rgb, a]), "RGBA")


def drop_shadow(img, offset=(0, 10), blur=14, opacity=0.45, pad=40):
    w, h = img.size
    canvas = Image.new("RGBA", (w + 2 * pad, h + 2 * pad), (0, 0, 0, 0))
    sh = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    a = img.split()[3].point(lambda v: int(v * opacity))
    sh.paste((0, 0, 0, 255), (pad + offset[0], pad + offset[1]), a)
    sh = sh.filter(ImageFilter.GaussianBlur(blur))
    canvas = Image.alpha_composite(canvas, sh)
    canvas.alpha_composite(img, (pad, pad))
    return canvas


# ---------------- conch shell ----------------
def _bulge(mask, power=0.5):
    """Smooth pillow dome (no medial-axis creases): blur the shape by a fraction of its own size."""
    m = (mask > 0).astype(np.float32)
    area = m.sum()
    if area == 0:
        return m
    sigma = max(2.0, 0.42 * math.sqrt(area / math.pi))
    d = cv2.GaussianBlur(m, (0, 0), sigma) * m
    d = d / d.max()
    return np.clip(d, 0, 1) ** power


def _smooth(pts, rounds=3):
    """Chaikin corner cutting so hand-placed outlines become organic curves."""
    for _ in range(rounds):
        out = []
        for i in range(len(pts)):
            a, b = np.array(pts[i]), np.array(pts[(i + 1) % len(pts)])
            out += [tuple(0.75 * a + 0.25 * b), tuple(0.25 * a + 0.75 * b)]
        pts = out
    return pts


def conch(S=1024, rotate=-32):
    """Queen conch built from sculpted parts (spire whorls, body whorl, knobs, flared lip, canal).
    Each part gets its own puffy height; the union keeps the creases between them, like real sutures."""
    cx, cy, U = S * 0.5, S * 0.52, S * 0.40

    def P(x, y):
        return int(cx + x * U), int(cy + y * U)

    def ell(x, y, rx, ry, ang=0):
        m = np.zeros((S, S), np.uint8)
        cv2.ellipse(m, P(x, y), (max(1, int(rx * U)), max(1, int(ry * U))), ang, 0, 360, 255, -1)
        return m

    def poly(pts):
        m = np.zeros((S, S), np.uint8)
        cv2.fillPoly(m, [np.array([P(x, y) for x, y in _smooth(pts)], np.int32)], 255)
        return cv2.GaussianBlur(m, (0, 0), S / 200) > 127

    H = np.zeros((S, S), np.float32)
    M = np.zeros((S, S), bool)

    def add(mask, scale, offset=0.0, power=0.5):
        nonlocal H, M
        mk = mask.astype(np.uint8) * 255 if mask.dtype == bool else mask
        h = _bulge(mk, power) * scale + offset * (mk > 0)
        H = np.maximum(H, h.astype(np.float32))
        M |= mk > 0

    # body whorl: broad shoulder, tapering to the canal
    body = poly([(-0.62, -0.30), (-0.66, -0.12), (-0.52, 0.22), (-0.30, 0.55), (-0.10, 0.80), (0.06, 0.80),
                 (0.30, 0.52), (0.55, 0.12), (0.64, -0.20), (0.50, -0.40), (0.0, -0.46), (-0.48, -0.42)])
    add(body, 1.0, 0.0, 0.55)
    # siphonal canal
    canal = np.zeros((S, S), np.uint8)
    for k in range(50):
        t = k / 49
        cv2.circle(canal, P(-0.02 - 0.16 * t * t, 0.72 + 0.42 * t), int((0.085 - 0.05 * t) * U), 255, -1)
    add(canal, 0.55, 0.15, 0.5)
    # shoulder knobs (the queen conch's crown)
    for i, kx in enumerate((-0.52, -0.30, -0.08, 0.14, 0.36)):
        add(ell(kx, -0.41 - 0.03 * (2 - abs(i - 2)), 0.075, 0.12), 0.5, 0.36, 0.75)
    # spire: stacked whorls, smaller and set back as they climb, each with its own little knobs
    for i in range(6):
        y = -0.55 - i * 0.105
        w = 0.42 - i * 0.068
        add(ell(0.02 * i, y, w, 0.105, -7), 0.5, 0.42 - i * 0.06, 0.65)
        if w > 0.16:
            add(ell(-(w - 0.03) + 0.02 * i, y - 0.04, 0.035, 0.05), 0.2, 0.52 - i * 0.06, 0.7)
            add(ell((w - 0.03) + 0.02 * i, y - 0.06, 0.035, 0.05), 0.2, 0.52 - i * 0.06, 0.7)
    add(ell(0.13, -1.19, 0.035, 0.06), 0.35, 0.08, 0.6)  # apex
    # flared outer lip (the wing) on the right, slightly thinner
    lip = poly([(0.40, -0.42), (0.70, -0.78), (0.88, -0.70), (0.86, -0.30), (0.74, 0.10), (0.48, 0.44), (0.24, 0.50)])
    add(lip, 0.45, 0.45, 0.5)
    yy, xx = np.mgrid[0:S, 0:S].astype(np.float32)
    bx, by = P(-0.05, -0.55)
    rr = np.hypot(xx - bx, yy - by) / U
    H += 0.008 * np.sin(rr * 34) * body * (rr > 0.3)
    # the aperture: a glossy hollow just inside the lip
    ax, ay = P(0.46, -0.02)
    H -= 0.55 * np.exp(-(((xx - ax) / (0.13 * U)) ** 2 + ((yy - ay) / (0.38 * U)) ** 2)) * M
    H = cv2.GaussianBlur(H, (0, 0), S / 600)
    m = (M * 255).astype(np.uint8)
    img = silver(m, H, depth=S / 7, rim_px=max(2, S // 260))
    img = img.rotate(rotate, resample=Image.BICUBIC, expand=True)
    return img.crop(img.getbbox())


# ---------------- 3D lettering ----------------
def text_mask(text, font_path, size, variation=None, pad=60):
    f = ImageFont.truetype(str(font_path), size)
    if variation:
        try:
            f.set_variation_by_name(variation)
        except Exception:
            pass
    l, t, r, b = f.getbbox(text)
    im = Image.new("L", (r - l + 2 * pad, b - t + 2 * pad), 0)
    ImageDraw.Draw(im).text((pad - l, pad - t), text, font=f, fill=255)
    return np.array(im)


def lettering(text, font_path, size=360, variation=None, power=0.45, grow=0):
    m = text_mask(text, font_path, size, variation)
    if grow:
        m = cv2.dilate(m, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (grow, grow)))
    m = cv2.GaussianBlur(m, (0, 0), 2)
    m = ((m > 127) * 255).astype(np.uint8)
    # inflate each glyph on its own scale so thin and thick strokes both look puffy
    h = height_from_mask(m, power, blur=2.5)
    img = silver(m, h, depth=size / 6.5, rim_px=max(2, size // 110))
    return img.crop(img.getbbox())


# ---------------- app icon ----------------
def app_icon(shell_img, S=1024):
    bg = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    yy, xx = np.mgrid[0:S, 0:S]
    r = np.hypot(xx - S * 0.5, yy - S * 0.42) / S
    base = np.dstack([8 + 30 * np.exp(-r * 5) * 0.6, 19 + 120 * np.exp(-r * 4.2) * 0.55, 31 + 100 * np.exp(-r * 4.2) * 0.45])
    sq = Image.fromarray(np.clip(base, 0, 255).astype(np.uint8), "RGB").convert("RGBA")
    mask = Image.new("L", (S, S), 0)
    ImageDraw.Draw(mask).rounded_rectangle([40, 40, S - 40, S - 40], radius=200, fill=255)
    bg.paste(sq, (0, 0), mask)
    s = shell_img.copy()
    s.thumbnail((int(S * 0.70), int(S * 0.70)), Image.LANCZOS)
    s = drop_shadow(s, offset=(0, 18), blur=22, opacity=0.6, pad=60)
    bg.alpha_composite(s, ((S - s.width) // 2, (S - s.height) // 2 + 10))
    return bg


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    shell = conch(1024)
    shell.save(OUT / "conch_full.png")
    small = shell.copy(); small.thumbnail((256, 256), Image.LANCZOS); small.save(OUT / "conch.png")
    # The script wordmark is Cole's own artwork (ui/public/cole-curates-title.png); this is the bubbly alternative.
    rounded = lettering("Cole Curates", FONTS / "Nunito-wght.ttf", 360, variation="Black", power=0.42, grow=12)
    rounded.thumbnail((1400, 300), Image.LANCZOS)
    rounded.save(OUT / "title_rounded.png")
    app_icon(shell).save(ROOT / "mac" / "icon_1024.png")
    # optional: Dock icon from the vector conch (render ui/public/conch.svg to a 1024px transparent PNG first)
    vec = ROOT / "mac" / "conch_vector_1024.png"
    if vec.exists():
        v = Image.open(vec).convert("RGBA")
        app_icon(v.crop(v.getbbox())).save(ROOT / "mac" / "icon_vector_1024.png")
    print("wrote", sorted(p.name for p in OUT.iterdir()))
