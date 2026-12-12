"""Cut an object out of its background so it can float beside Cole (like the products in her gift-guide edit).

Order of attempts:
1. the picture already has a transparent background -> just trim it
2. on a Mac (macOS 14+): Apple's own "lift subject" (the Vision framework, same as long-press in Photos),
   run in a separate process so a problem there can never take the app down
3. a plain background (white product shot, solid screenshot) -> flood-fill it away from the edges
Returns True when dst holds a transparent PNG, False when the picture should stay a framed photo.

Run directly on a Mac to test:  python -m engine.cutout in.jpg out.png
"""
import subprocess, sys, tempfile
from pathlib import Path
import numpy as np
from PIL import Image, ImageFilter, ImageOps

from .config import IS_MAC, ROOT


def _trim(img, margin=6):
    a = np.array(img.getchannel("A"))
    ys, xs = np.where(a > 8)
    if not len(xs):
        return img
    x0, x1, y0, y1 = max(xs.min() - margin, 0), min(xs.max() + margin + 1, img.width), \
        max(ys.min() - margin, 0), min(ys.max() + margin + 1, img.height)
    return img.crop((x0, y0, x1, y1))


def already_transparent(img):
    if img.mode != "RGBA":
        return False
    a = np.array(img.getchannel("A"))
    return (a < 10).mean() > 0.03


def plain_background(img, tol=34):
    """Flood-fill a near-uniform border colour away. None when the background isn't plain."""
    import cv2
    rgb = np.array(img.convert("RGB")).astype(np.int16)
    h, w = rgb.shape[:2]
    border = np.concatenate([rgb[0], rgb[-1], rgb[:, 0], rgb[:, -1]])
    med = np.median(border, axis=0)
    near = (np.abs(border - med).max(axis=1) < tol).mean()
    if near < 0.85:
        return None
    diff = (np.abs(rgb - med).max(axis=2) < tol).astype(np.uint8)
    # background = plain-coloured pixels connected to the edge
    n, lab = cv2.connectedComponents(diff, connectivity=4)
    edge = set(np.unique(np.concatenate([lab[0], lab[-1], lab[:, 0], lab[:, -1]]))) - {0}
    if not edge:
        return None
    bg = np.isin(lab, list(edge)) & (diff == 1)
    # background showing through gaps (a suitcase handle, a ring): enclosed patches that are the
    # background colour almost exactly and flat. Stricter than the edge fill so white parts of the
    # object itself stay.
    tight = (np.abs(rgb - med).max(axis=2) < max(8, tol // 3)).astype(np.uint8)
    n2, lab2, stats2, _ = cv2.connectedComponentsWithStats(tight & (~bg).astype(np.uint8), connectivity=4)
    gray = rgb.mean(axis=2)
    for k in range(1, n2):
        if stats2[k, 4] >= max(300, h * w * 0.0008):
            m = lab2 == k
            if gray[m].std() < 5:
                bg |= m
    fg = (~bg).astype(np.uint8) * 255
    if fg.mean() / 255 < 0.03 or fg.mean() / 255 > 0.97:
        return None
    fg = cv2.morphologyEx(fg, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
    alpha = Image.fromarray(fg).filter(ImageFilter.GaussianBlur(1.1))
    out = img.convert("RGBA")
    out.putalpha(alpha)
    return out


def mac_subject_lift(src, dst):
    """Apple Vision foreground mask (macOS 14+). Runs in this module's __main__ in a child process."""
    if not IS_MAC:
        return False
    try:
        r = subprocess.run([sys.executable, "-m", "engine.cutout", "--vision", str(src), str(dst)], cwd=str(ROOT),
                           capture_output=True, text=True, timeout=45)
        ok = r.returncode == 0 and Path(dst).exists() and Path(dst).stat().st_size > 0
        if not ok:
            print(f"[cutout] subject lift failed ({r.returncode}): {(r.stderr or '').strip()[-800:]}", file=sys.stderr)
        return ok
    except Exception as e:
        print(f"[cutout] subject lift error: {e}", file=sys.stderr)
        return False


def _vision(src, dst):
    import Vision, Quartz
    from Foundation import NSURL
    handler = Vision.VNImageRequestHandler.alloc().initWithURL_options_(NSURL.fileURLWithPath_(str(src)), None)
    req = Vision.VNGenerateForegroundInstanceMaskRequest.alloc().init()
    ok, err = handler.performRequests_error_([req], None)
    if not ok or not req.results():
        raise SystemExit(2)
    obs = req.results()[0]
    buf, err = obs.generateMaskedImageOfInstances_fromRequestHandler_croppedToInstancesExtent_error_(
        obs.allInstances(), handler, True, None)
    if buf is None:
        raise SystemExit(3)
    ci = Quartz.CIImage.imageWithCVPixelBuffer_(buf)
    ctx = Quartz.CIContext.contextWithOptions_(None)
    cs = Quartz.CGColorSpaceCreateWithName(Quartz.kCGColorSpaceSRGB)
    ok, err = ctx.writePNGRepresentationOfImage_toURL_format_colorSpace_options_error_(
        ci, NSURL.fileURLWithPath_(str(dst)), Quartz.kCIFormatRGBA8, cs, {}, None)
    if not ok:
        raise SystemExit(4)


def make_cutout(src, dst):
    img = ImageOps.exif_transpose(Image.open(src))
    if already_transparent(img.convert("RGBA") if img.mode in ("LA", "P") else img):
        _trim(img.convert("RGBA")).save(dst)
        return True
    with tempfile.TemporaryDirectory() as td:
        flat = Path(td) / "in.png"
        img.convert("RGB").save(flat)
        lifted = Path(td) / "out.png"
        if mac_subject_lift(flat, lifted):
            out = Image.open(lifted).convert("RGBA")
            if already_transparent(out):
                _trim(out).save(dst)
                return True
    out = plain_background(img)
    if out is not None:
        _trim(out).save(dst)
        return True
    return False


if __name__ == "__main__":
    if sys.argv[1] == "--vision":
        _vision(sys.argv[2], sys.argv[3])
    else:
        print("cut out:", make_cutout(sys.argv[1], sys.argv[2]))
