import os, sys, shutil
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


def ffmpeg_bin(name="ffmpeg"):
    p = shutil.which(name)
    for cand in ("/opt/homebrew/bin/" + name, "/usr/local/bin/" + name):
        if not p and Path(cand).exists():
            p = cand
    if not p:
        raise RuntimeError(f"{name} not found. Install it with: brew install ffmpeg")
    return p


def video_encoder_args(quality="final"):
    """Hardware H.264 on Apple silicon (fast), x264 elsewhere."""
    if IS_MAC:
        return ["-c:v", "h264_videotoolbox", "-b:v", "14M" if quality == "final" else "10M", "-allow_sw", "1"]
    return ["-c:v", "libx264", "-preset", "veryfast" if quality != "final" else "medium",
            "-crf", "18" if quality != "final" else "20"]
