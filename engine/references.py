"""Learn my style: download reference reels (for study only), measure their editing, and let Claude
write Cole's own style guide from the numbers and a few frames.

Measured per reel, so the guide has exact values instead of vibes:
- length, number of shots and average shot length (ffmpeg scene detection)
- speaking pace (words per second), pauses, and what is said in the first 3 seconds (whisper)
- 8 frames, 4 of them inside the first 3 seconds, so Claude can see text, graphics and colors
"""
import base64, re, subprocess
from pathlib import Path
from .config import DATA_DIR, ffmpeg_bin
from . import media, transcribe

REF_DIR = DATA_DIR / "references"


def download(url):
    import yt_dlp
    REF_DIR.mkdir(parents=True, exist_ok=True)
    opts = {"outtmpl": str(REF_DIR / "%(extractor)s-%(id)s.%(ext)s"), "format": "mp4/best[height<=1920]/best",
            "quiet": True, "no_warnings": True, "noplaylist": True}
    with yt_dlp.YoutubeDL(opts) as ydl:
        info = ydl.extract_info(url, download=True)
        path = Path(ydl.prepare_filename(info))
    return path, {"title": info.get("title") or "", "caption": (info.get("description") or "")[:1500],
                  "creator": info.get("uploader") or info.get("channel") or ""}


def shot_times(path, threshold=0.3):
    r = subprocess.run([ffmpeg_bin(), "-hide_banner", "-i", str(path), "-vf",
                        f"scale=270:-2,select='gt(scene,{threshold})',showinfo", "-an", "-f", "null", "-"],
                       capture_output=True, text=True)
    return [float(m) for m in re.findall(r"pts_time:([\d.]+)", r.stderr)]


def frames(path, duration, work):
    times = [0.2, 0.9, 1.8, 2.8] + [duration * f for f in (0.3, 0.5, 0.7, 0.9)]
    out = []
    for i, t in enumerate(times):
        f = work / f"f{i}.jpg"
        subprocess.run([ffmpeg_bin(), "-v", "error", "-y", "-ss", f"{min(t, max(duration - 0.1, 0)):.2f}", "-i", str(path),
                        "-frames:v", "1", "-vf", "scale=432:-2", "-q:v", "4", str(f)], check=True)
        if f.exists():
            out.append((round(t, 1), base64.b64encode(f.read_bytes()).decode()))
            f.unlink()
    return out


def analyze(path, meta):
    info = media.probe(path)
    dur = info["duration"]
    cuts = shot_times(path)
    work = REF_DIR / (path.stem + "_work")
    work.mkdir(parents=True, exist_ok=True)
    m = {**meta, "file": path.name, "duration": round(dur, 1), "shots": len(cuts) + 1,
         "avg_shot_seconds": round(dur / (len(cuts) + 1), 2), "cut_times": [round(c, 1) for c in cuts[:60]]}
    if info["has_audio"]:
        wav = work / "a.wav"
        media.extract_audio(path, wav)
        words = transcribe.transcribe(wav, dur)["words"]
        wav.unlink()
        if words:
            talk = sum(w["e"] - w["s"] for w in words)
            gaps = [b["s"] - a["e"] for a, b in zip(words, words[1:])]
            m.update(words_per_second=round(len(words) / max(dur, 1), 2),
                     talking_share=round(float(talk / max(dur, 1)), 2),
                     pauses_over_half_second=sum(1 for g in gaps if g > 0.5),
                     first_3_seconds_said=" ".join(w["w"] for w in words if w["s"] < 3.0),
                     transcript=" ".join(w["w"] for w in words)[:2500])
    m["frames"] = frames(path, dur, work)
    work.rmdir()
    return m


def learn(urls, api_key, on_progress=None):
    """Download + measure each reel, then have Claude write style.md and matching Look values."""
    from . import ai, brand
    studies, problems = [], []
    for i, url in enumerate(urls):
        try:
            if on_progress:
                on_progress(f"downloading reel {i + 1} of {len(urls)}", i / (len(urls) + 1))
            path, meta = download(url)
            if on_progress:
                on_progress(f"studying reel {i + 1} of {len(urls)}", (i + 0.5) / (len(urls) + 1))
            studies.append(analyze(path, {**meta, "url": url}))
        except Exception as e:
            problems.append(f"{url}: {str(e)[:200]}")
    if not studies:
        raise RuntimeError("Couldn't open any of those reels. " + " | ".join(problems))
    if on_progress:
        on_progress("Claude is writing your style guide", len(urls) / (len(urls) + 1))
    guide = ai.write_style_guide(studies, brand.context(), api_key)
    brand.write("style", guide["style_md"])
    return {"look": guide["look"], "studied": len(studies), "skipped": problems}
