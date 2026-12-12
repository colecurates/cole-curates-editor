import os, re, sys, shutil
from pathlib import Path

APP_NAME = "Cole Curates Studio"
ROOT = Path(__file__).resolve().parent.parent
ASSETS = ROOT / "assets"
FONTS = ASSETS / "fonts"
STICKERS = ASSETS / "stickers"
UI_DIST = ROOT / "ui" / "dist"

DATA_DIR = Path(os.environ.get("STUDIO_DATA", Path.home() / "Movies" / APP_NAME))
PROJECTS_DIR = DATA_DIR / "projects"
EXPORTS_DIR = DATA_DIR / "exports"
SETTINGS_FILE = DATA_DIR / "settings.json"
for d in (PROJECTS_DIR, EXPORTS_DIR):
    d.mkdir(parents=True, exist_ok=True)

IS_MAC = sys.platform == "darwin"
W, H, FPS = 1080, 1920, 30
WHISPER_MODEL = os.environ.get("STUDIO_WHISPER", "small")


# Homebrew's plain "ffmpeg" formula has no libass (no burned-in captions), so prefer
# the keg-only "ffmpeg-full" build, which does. Order: ffmpeg-full, PATH, Homebrew bins.
_FULL_KEGS = ("/opt/homebrew/opt/ffmpeg-full/bin/", "/usr/local/opt/ffmpeg-full/bin/")
_BIN_CACHE = {}


def ffmpeg_bin(name="ffmpeg"):
    if name in _BIN_CACHE:
        return _BIN_CACHE[name]
    cands = [k + name for k in _FULL_KEGS]
    if os.environ.get("STUDIO_FFMPEG_DIR"):
        cands.insert(0, os.path.join(os.environ["STUDIO_FFMPEG_DIR"], name))
    p = next((c for c in cands if Path(c).exists()), None)
    p = p or shutil.which(name)
    for cand in ("/opt/homebrew/bin/" + name, "/usr/local/bin/" + name):
        if not p and Path(cand).exists():
            p = cand
    if not p:
        raise RuntimeError(f"{name} not found. Install it with: brew install ffmpeg-full")
    _BIN_CACHE[name] = p
    return p


def ffmpeg_has_libass():
    """True when the ffmpeg we found can burn ASS captions."""
    if "libass" not in _BIN_CACHE:
        import subprocess
        try:
            out = subprocess.run([ffmpeg_bin(), "-hide_banner", "-filters"], capture_output=True, text=True, timeout=20).stdout
            _BIN_CACHE["libass"] = any(line.split()[1:2] == ["ass"] for line in out.splitlines() if line.strip())
        except Exception:
            _BIN_CACHE["libass"] = False
    return _BIN_CACHE["libass"]


def ffmpeg_major():
    """Major version of the ffmpeg we use (0 when it can't be read, e.g. a git build)."""
    if "major" not in _BIN_CACHE:
        import subprocess
        try:
            out = subprocess.run([ffmpeg_bin(), "-hide_banner", "-version"], capture_output=True, text=True, timeout=20).stdout
            m = re.search(r"ffmpeg version n?(\d+)\.", out)
            _BIN_CACHE["major"] = int(m.group(1)) if m else 0
        except Exception:
            _BIN_CACHE["major"] = 0
    return _BIN_CACHE["major"]


def filter_script_args(path):
    """Read the filter graph from a file. ffmpeg 7+ spells it "-/filter_complex <file>" (8.x+ dropped
    -filter_complex_script, which Cole's ffmpeg-full 9.1 refuses); older builds only know the old name."""
    major = ffmpeg_major()
    return ["-/filter_complex", str(path)] if (major >= 7 or major == 0) else ["-filter_complex_script", str(path)]


def video_encoder_args(quality="final"):
    """Hardware H.264 on Apple silicon (fast), x264 elsewhere."""
    if IS_MAC:
        return ["-c:v", "h264_videotoolbox", "-b:v", "14M" if quality == "final" else "10M", "-allow_sw", "1"]
    return ["-c:v", "libx264", "-preset", "veryfast" if quality != "final" else "medium",
            "-crf", "18" if quality != "final" else "20"]
