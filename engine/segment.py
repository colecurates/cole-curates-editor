"""Find Cole in each frame of the title window so the title can sit behind her ("text behind me").

On a Mac: Apple's Vision person segmentation (macOS 12+), the same tech as Portrait mode and the
FaceTime background blur. It runs in a child process, over a folder of frames, with a sequence handler
so the outline stays steady from one frame to the next. Nothing leaves the computer.
For development on other machines only: STUDIO_SEG_PY may name a Python that has rembg installed.

Masks are saved as PNGs whose alpha is the person (white + alpha), so the preview can use them on a
canvas and the export can pull the alpha out with ffmpeg. They are cached per cut, so re-exporting
the same cut doesn't redo them.

Run on a Mac to test:  python -m engine.segment --vision <frames_dir> <masks_dir>
"""
import hashlib, json, os, shutil, subprocess, sys, tempfile, threading, time
from pathlib import Path

from .config import IS_MAC, ROOT, FPS, ffmpeg_bin

VERSION = 1
MASK_W, MASK_H = 720, 1280


def window(timeline, hd):
    """[(src_start, length)] of source footage that plays during the first hd seconds of the video."""
    out, o = [], 0.0
    for c in timeline:
        if o >= hd:
            break
        d = c["src_end"] - c["src_start"]
        out.append((round(c["src_start"], 3), round(min(d, hd - o), 3)))
        o += d
    return out


def key_for(timeline, hd):
    return hashlib.sha1(json.dumps([VERSION, round(hd, 2), window(timeline, hd)]).encode()).hexdigest()[:12]


def mask_dir(pdir, timeline, hd):
    return Path(pdir) / "masks" / key_for(timeline, hd)


def ready(pdir, timeline, hd):
    d = mask_dir(pdir, timeline, hd)
    return d.is_dir() and (d / "done").exists()


def available():
    return IS_MAC or bool(os.environ.get("STUDIO_SEG_PY"))


def _extract(src, win, frames):
    n = 1
    for (ss, ln) in win:
        subprocess.run([ffmpeg_bin(), "-v", "error", "-y", "-ss", f"{ss:.3f}", "-t", f"{ln:.3f}", "-i", str(src),
                        "-vf", f"fps={FPS},scale={MASK_W}:{MASK_H}", "-start_number", str(n),
                        str(frames / "f%04d.png")], check=True)
        n = len(list(frames.glob("f*.png"))) + 1
    return n - 1


def _to_alpha(masks):
    """Grey masks -> white PNGs whose alpha is the person (what the canvas and ffmpeg both read).
    Safe to run twice: files that are already converted are left alone."""
    from PIL import Image, ImageFilter
    for f in sorted(masks.glob("m*.png")):
        im = Image.open(f)
        if im.mode == "LA" and im.size == (MASK_W, MASK_H):
            continue
        g = im.convert("L")
        if g.size != (MASK_W, MASK_H):
            g = g.resize((MASK_W, MASK_H), Image.BILINEAR)
        g = g.filter(ImageFilter.GaussianBlur(0.8))
        out = Image.new("LA", g.size, 255)
        out.putalpha(g)
        out.save(f, optimize=True)


def head_top(masks):
    """Where the top of Cole's head usually is during the title, in 1920-tall video pixels (None if unclear).
    Median over the frames, so a hand raised above the head for a moment doesn't move it."""
    import numpy as np
    from PIL import Image
    tops = []
    for f in sorted(masks.glob("m*.png"))[::3]:
        a = np.asarray(Image.open(f).getchannel("A")) > 128
        rows = np.where(a.sum(axis=1) >= 12)[0]
        if len(rows):
            tops.append(int(rows[0]))
    if not tops:
        return None
    return int(round(float(np.median(tops)) * 1920 / MASK_H))


_LOCKS, _LOCKS_GUARD = {}, threading.Lock()


def _lock(pdir):
    with _LOCKS_GUARD:
        return _LOCKS.setdefault(str(Path(pdir).resolve()), threading.Lock())


def person_masks(pdir, src, timeline, hd, on_progress=None):
    """Make (or reuse) the masks for the title window. Returns the folder, or None when not possible here.
    One build per project at a time (a second request waits and reuses it), built in a scratch folder
    and moved into place only when complete, so a half-made or doubled-up set is never used."""
    d = mask_dir(pdir, timeline, hd)
    if (d / "done").exists():
        return d
    if not available():
        return None
    with _lock(pdir):
        if (d / "done").exists():
            return d
        root = Path(pdir) / "masks"
        root.mkdir(parents=True, exist_ok=True)
        # one cut's masks at a time: older ones (and any scratch left by a crash) go
        for old in root.iterdir():
            if old != d:
                shutil.rmtree(old, ignore_errors=True)
        shutil.rmtree(d, ignore_errors=True)
        tmp = root / f".build-{d.name}"
        tmp.mkdir()
        try:
            with tempfile.TemporaryDirectory() as td:
                frames = Path(td)
                n = _extract(src, window(timeline, hd), frames)
                if not n:
                    return None
                if on_progress:
                    on_progress(0.15)
                if IS_MAC:
                    cmd = [sys.executable, "-m", "engine.segment", "--vision", str(frames), str(tmp)]
                else:
                    cmd = [os.environ["STUDIO_SEG_PY"], "-m", "engine.segment", "--rembg", str(frames), str(tmp)]
                try:
                    r = subprocess.run(cmd, cwd=str(ROOT), capture_output=True, text=True, timeout=60 + 6 * n)
                except subprocess.TimeoutExpired:
                    print("[segment] timed out", file=sys.stderr)
                    return None
                got = len(list(tmp.glob("m*.png")))
                if r.returncode != 0 or got < n * 0.9:
                    print(f"[segment] failed ({r.returncode}, {got}/{n}): {(r.stderr or '').strip()[-800:]}",
                          file=sys.stderr)
                    return None
            if on_progress:
                on_progress(0.9)
            _to_alpha(tmp)
            info = {"frames": got, "fps": FPS, "w": MASK_W, "h": MASK_H, "head_y": head_top(tmp),
                    "v": int(time.time())}
            (tmp / "done").write_text(json.dumps(info))
            tmp.rename(d)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
    if on_progress:
        on_progress(1.0)
    return d


def info(pdir, timeline, hd):
    d = mask_dir(pdir, timeline, hd)
    if not (d / "done").exists():
        return None
    data = json.loads((d / "done").read_text())
    if "head_y" not in data or "v" not in data:   # masks made before v0.6.4
        try:
            data.setdefault("head_y", head_top(d))
            data.setdefault("v", int((d / "done").stat().st_mtime))
            (d / "done").write_text(json.dumps(data))
        except Exception:
            pass
    return {**data, "key": d.name}


# ---------- child-process backends ----------

def _vision_dir(in_dir, out_dir):
    import Vision, Quartz
    from Foundation import NSURL
    req = Vision.VNGeneratePersonSegmentationRequest.alloc().initWithCompletionHandler_(None)   # plain init is unavailable
    req.setQualityLevel_(0)                  # accurate
    req.setOutputPixelFormat_(1278226488)    # kCVPixelFormatType_OneComponent8
    seq = Vision.VNSequenceRequestHandler.alloc().init()
    ctx = Quartz.CIContext.contextWithOptions_(None)
    cs = Quartz.CGColorSpaceCreateWithName(Quartz.kCGColorSpaceSRGB)
    for f in sorted(Path(in_dir).glob("f*.png")):
        ok, err = seq.performRequests_onImageURL_error_([req], NSURL.fileURLWithPath_(str(f)), None)
        if not ok or not req.results():
            print(f"vision failed on {f.name}: {err}", file=sys.stderr)
            raise SystemExit(2)
        buf = req.results()[0].pixelBuffer()
        dst = Path(out_dir) / ("m" + f.name[1:])
        ci = Quartz.CIImage.imageWithCVPixelBuffer_(buf)
        ok = False
        if ci is not None:
            ok, err = ctx.writePNGRepresentationOfImage_toURL_format_colorSpace_options_error_(
                ci, NSURL.fileURLWithPath_(str(dst)), Quartz.kCIFormatRGBA8, cs, {}, None)
        if not ok:   # read the bytes straight out of the pixel buffer instead
            import numpy as np
            from PIL import Image
            Quartz.CVPixelBufferLockBaseAddress(buf, 1)
            try:
                w, h = Quartz.CVPixelBufferGetWidth(buf), Quartz.CVPixelBufferGetHeight(buf)
                bpr = Quartz.CVPixelBufferGetBytesPerRow(buf)
                raw = Quartz.CVPixelBufferGetBaseAddress(buf).as_buffer(bpr * h)
                a = np.frombuffer(raw, dtype=np.uint8).reshape(h, bpr)[:, :w]
                Image.fromarray(a.copy(), "L").save(dst)
            finally:
                Quartz.CVPixelBufferUnlockBaseAddress(buf, 1)


def _rembg_dir(in_dir, out_dir):
    from PIL import Image
    from rembg import new_session, remove
    try:
        sess = new_session("u2net_human_seg")
    except Exception:
        sess = new_session("isnet-general-use")
    for f in sorted(Path(in_dir).glob("f*.png")):
        img = Image.open(f).convert("RGB")
        small = img.resize((img.width // 2, img.height // 2))
        m = remove(small, session=sess, only_mask=True)
        m.resize(img.size).save(Path(out_dir) / ("m" + f.name[1:]))


if __name__ == "__main__":
    if sys.argv[1] == "--vision":
        _vision_dir(sys.argv[2], sys.argv[3])
    elif sys.argv[1] == "--rembg":
        _rembg_dir(sys.argv[2], sys.argv[3])
