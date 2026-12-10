"""ffmpeg helpers: probe, vertical proxy, audio extraction, with progress callbacks."""
import json, re, subprocess
from .config import ffmpeg_bin, video_encoder_args, W, H, FPS


def probe(path):
    out = subprocess.check_output([ffmpeg_bin("ffprobe"), "-v", "error", "-print_format", "json",
                                   "-show_format", "-show_streams", str(path)])
    info = json.loads(out)
    v = next(s for s in info["streams"] if s["codec_type"] == "video")
    rot = 0
    for sd in v.get("side_data_list", []) or []:
        if "rotation" in sd:
            rot = int(sd["rotation"])
    w, h = int(v["width"]), int(v["height"])
    if abs(rot) in (90, 270):
        w, h = h, w
    return {"duration": float(info["format"]["duration"]), "width": w, "height": h,
            "has_audio": any(s["codec_type"] == "audio" for s in info["streams"])}


def run_with_progress(cmd, duration, on_progress=None):
    """Run ffmpeg with -progress pipe:1 and report 0..1."""
    cmd = cmd[:1] + ["-progress", "pipe:1", "-nostats"] + cmd[1:]
    p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    for line in p.stdout:
        m = re.match(r"out_time_us=(\d+)", line.strip())
        if m and on_progress and duration:
            on_progress(min(int(m.group(1)) / 1e6 / duration, 1.0))
    err = p.stderr.read()
    if p.wait() != 0:
        raise RuntimeError("ffmpeg failed: " + err[-800:])


def vertical_filter(src_w, src_h):
    """Fit to 1080x1920: scale and center-crop (landscape gets a center crop)."""
    return (f"scale={W}:{H}:force_original_aspect_ratio=increase:flags=bicubic,"
            f"crop={W}:{H},setsar=1,fps={FPS}")


def make_proxy(src, dst, info, on_progress=None):
    cmd = [ffmpeg_bin(), "-v", "error", "-y", "-i", str(src), "-map", "0:v:0"]
    if info["has_audio"]:
        cmd += ["-map", "0:a:0"]
    cmd += ["-vf", vertical_filter(info["width"], info["height"])] + video_encoder_args("proxy")
    cmd += ["-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-movflags", "+faststart", str(dst)]
    run_with_progress(cmd, info["duration"], on_progress)


def extract_audio(src, dst):
    subprocess.run([ffmpeg_bin(), "-v", "error", "-y", "-i", str(src), "-vn", "-ac", "1", "-ar", "16000", str(dst)],
                   check=True)


def thumbnail(src, dst, t=1.0):
    subprocess.run([ffmpeg_bin(), "-v", "error", "-y", "-ss", str(t), "-i", str(src), "-frames:v", "1",
                    "-vf", "scale=360:-2", str(dst)], check=True)
