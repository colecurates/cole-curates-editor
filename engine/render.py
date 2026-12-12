"""Render a project to a finished 9:16 MP4: cut -> captions/hook/labels (libass) -> chrome accents -> loudness."""
import json, os, re, subprocess, tempfile
from pathlib import Path
from .config import ffmpeg_bin, video_encoder_args, filter_script_args, FONTS, STICKERS, W, H, FPS
from .media import run_with_progress
from .story import plan_clips, Audio
from . import cards as C
from . import titles as T
from .titles import wrap
from . import segment, cta as CTA

DEFAULT_STYLE = {
    "preset": "emo_beach",
    "caption_font": "TikTok Sans SemiBold", "caption_size": 62, "caption_y": 1010, "caption_case": "lower",
    "caption_color": "#FFFFFF",
    "hook_font": "TikTok Sans Bold", "hook_size": 82, "hook_y": 90, "hook_color": "#FFFFFF",
    "kicker_font": "TikTok Sans Bold Slant", "kicker_size": 50, "kicker_color": "#62E8C4",
    "label_size": 46, "label_y": 150, "label_dur": 2.6,
    "accents": False, "accent_sticker": "star4",
    "pop": False, "pop_color": "#FF6F61", "pop_scale": 118, "pop_numbers": False,
    # top label that stays on the whole video (like "backpacker gift guide" in Cole's own edit)
    "topic": "", "topic_font": "TikTok Sans SemiBold", "topic_size": 58, "topic_y": 230, "topic_color": "#FFFFFF",
    "grade": "eq=saturation=1.08:contrast=1.03,colorbalance=rs=0.02:bs=-0.01",
}


STICKER_NAMES = ("star4", "star", "sparkle", "shell", "swirl")

# One-click looks (like HyperFrames presets, but in Cole's colors). Each only sets the keys it lists.
PRESETS = {
    "emo_beach": {"label": "Emo beach", "caption_case": "lower", "caption_color": "#FFFFFF", "hook_color": "#FFFFFF",
                  "kicker_color": "#62E8C4", "accent_sticker": "star4",
                  "grade": "eq=saturation=1.12:contrast=1.06,colorbalance=rs=-0.01:bs=0.03"},
    "sunset_coral": {"label": "Sunset coral", "caption_case": "lower", "caption_color": "#FFF4B8", "hook_color": "#FFFFFF",
                     "kicker_color": "#FF6F61", "accent_sticker": "shell",
                     "grade": "eq=saturation=1.1:contrast=1.03,colorbalance=rs=0.05:bs=-0.03"},
    "caribbean_blue": {"label": "Caribbean blue", "caption_case": "upper", "caption_color": "#FFFFFF",
                       "hook_color": "#FFFFFF", "kicker_color": "#00AAE4", "accent_sticker": "swirl",
                       "grade": "eq=saturation=1.18:contrast=1.04,colorbalance=bs=0.04:gs=0.01"},
    "clean_beach": {"label": "Clean & simple", "caption_case": "as_said", "caption_color": "#FFFFFF",
                    "hook_color": "#FFFFFF", "kicker_color": "#FFF4B8",
                    "grade": "eq=saturation=1.05:contrast=1.02"},
}

# What Claude (and "Learn my style") may change, with safe ranges.
LOOK_RANGES = {"caption_size": (40, 110), "caption_y": (500, 1650), "hook_size": (56, 130), "hook_y": (40, 600),
               "kicker_size": (30, 80), "label_size": (30, 80), "label_y": (60, 600), "label_dur": (1.0, 5.0)}
LOOK_COLORS = ("caption_color", "kicker_color", "hook_color", "pop_color")


def clean_look(changes):
    """Keep only known look keys with sane values; numbers are clamped into range."""
    out = {}
    for k, v in changes.items():
        try:
            if k in LOOK_RANGES:
                lo, hi = LOOK_RANGES[k]
                out[k] = max(lo, min(hi, float(v)))
                if k != "label_dur":
                    out[k] = int(round(out[k]))
            elif k in LOOK_COLORS and re.fullmatch(r"#?[0-9a-fA-F]{6}", str(v).strip()):
                out[k] = "#" + str(v).strip().lstrip("#").upper()
            elif k == "caption_case" and v in ("lower", "upper", "as_said"):
                out[k] = v
            elif k in ("accents", "pop", "pop_numbers"):
                out[k] = str(v).lower() in ("true", "1", "yes", "on")
            elif k == "accent_sticker" and v in STICKER_NAMES:
                out[k] = v
            elif k == "preset" and v in PRESETS:
                out.update({x: y for x, y in PRESETS[v].items() if x != "label"}, preset=v)
        except (TypeError, ValueError):
            pass
    return out


_NUM = re.compile(r"[\d$%€£]|^(hundred|thousand|million|billion|k)$", re.I)


def is_number_word(t):
    """Money, counts and percentages pop automatically: they are what viewers remember."""
    return bool(_NUM.search(t.strip()))


def sentence_out_times(project, timeline):
    """When each kept sentence starts in the finished video."""
    byid = {s["id"]: s for s in project["sentences"]}
    out = {}
    for c in timeline:
        for sid in c["sids"]:
            out[sid] = c["out"] + max(0.0, byid[sid]["start"] - c["src_start"])
    return out


def ass_color(hex_rgb, alpha=0):
    h = hex_rgb.lstrip("#")
    r, g, b = h[0:2], h[2:4], h[4:6]
    return f"&H{alpha:02X}{b}{g}{r}".upper()


def ts(t):
    t = max(t, 0)
    return f"{int(t // 3600)}:{int(t % 3600 // 60):02d}:{t % 60:05.2f}"


def apply_fixes(tokens, fixes):
    """tokens: [[time, text]]; fixes: [["chat you pt", "ChatGPT"], ...] (multi-word aware)."""
    for ph, rep in fixes:
        toks = ph.lower().split()
        k = 0
        while k <= len(tokens) - len(toks):
            if [re.sub(r"[^\w']", "", x[1].lower()) for x in tokens[k:k + len(toks)]] == toks:
                tokens[k][1] = rep
                del tokens[k + 1:k + len(toks)]
            k += 1
    return tokens


def ass_header(S):
    return f"""[Script Info]
ScriptType: v4.00+
PlayResX: {W}
PlayResY: {H}
WrapStyle: 2
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Cap,{S['caption_font']},{S['caption_size']},{ass_color(S['caption_color'])},&H00FFFFFF,&H00000000,&H9C000000,0,0,0,0,100,100,{S.get('caption_spacing', 0)},0,1,0,2,5,0,0,0,1
Style: Kicker,{S['kicker_font']},{S['kicker_size']},{ass_color(S['kicker_color'])},&H00FFFFFF,&H00000000,&H9C000000,0,0,0,0,100,100,0,0,1,0,2,8,60,60,{S['hook_y']},1
Style: Hook,{S['hook_font']},{S['hook_size']},{ass_color(S['hook_color'])},&H00FFFFFF,&H00000000,&H9C000000,0,0,0,0,100,100,0,0,1,0,2,8,70,70,{S['hook_y'] + S['kicker_size'] + 16},1
Style: Label,{S['caption_font']},{S['label_size']},&H00FFFFFF,&H00FFFFFF,&H00000000,&H9C000000,0,0,0,0,100,100,0,0,1,0,2,8,60,60,{S['label_y']},1
Style: Topic,{S.get('topic_font', 'TikTok Sans SemiBold')},{S.get('topic_size', 58)},{ass_color(S.get('topic_color', '#FFFFFF'))},&H00FFFFFF,&H00000000,&H9C000000,0,0,0,0,100,100,0,0,1,0,2,8,60,60,{S.get('topic_y', 230)},1
{T.title_styles_ass(S)}
[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""


def build_title_ass(project, style):
    """Only the title (kicker + headline): drawn first when it sits behind Cole."""
    return ass_header(style) + "\n".join(T.title_events(project.get("hook", {}), style, "back")) + "\n"


def build_ass(project, timeline, total, style, include_title=True):
    words = project["transcript"]["words"]
    hook = project.get("hook", {})
    S = style
    hdr = ass_header(S)
    ev = []
    toks = []
    for c in timeline:
        for i, w in enumerate(words):
            if c["src_start"] <= w["s"] < c["src_end"]:
                t = re.sub(r"[.,!?;:]+$", "", w["w"])
                if t:
                    toks.append([c["out"] + (w["s"] - c["src_start"]), t, i])
    toks = apply_fixes(toks, project.get("fixes", []))
    pops = set(project.get("emphasis", [])) if S.get("pop") else set()
    sc = int(S.get("pop_scale", 118))
    pop_tag = (r"\c%s\fscx%d\fscy%d\t(0,90,\fscx%d\fscy%d)\t(90,200,\fscx%d\fscy%d)"
               % (ass_color(S.get("pop_color", "#FF6F61")), sc, sc, sc + 12, sc + 12, sc, sc))
    for k, (o, t, wi) in enumerate(toks):
        nxt = toks[k + 1][0] if k + 1 < len(toks) else o + 0.5
        t = t.lower() if S["caption_case"] == "lower" else (t.upper() if S["caption_case"] == "upper" else t)
        pop = bool(S.get("pop")) and (wi in pops or (S.get("pop_numbers") and is_number_word(t)))
        ev.append(r"Dialogue: 1,%s,%s,Cap,,0,0,0,,{\pos(%d,%d)\blur0.6%s}%s"
                  % (ts(o), ts(min(nxt, o + 0.9)), W // 2, S["caption_y"], pop_tag if pop else "", t))
    hd = float(hook.get("dur", 4.0))
    topic = (S.get("topic") or "").strip()
    if topic:
        # the top label stays the whole video; with a hook on screen it comes in as the hook leaves
        t0 = hd if hook.get("text") else 0
        ev.append(r"Dialogue: 2,%s,%s,Topic,,0,0,0,,{\fad(250,0)\blur0.5}%s" % (ts(t0), ts(total), wrap(topic, S.get("topic_font", "TikTok Sans SemiBold"), S.get("topic_size", 58))))
    # with the title behind Cole, only its front part (if any) is drawn here, on top of her
    ev += T.title_events(hook, S, "all" if include_title else "front")
    labels = []
    byid = {s["id"]: s for s in project["sentences"]}
    for c in timeline:
        for sid in c["sids"]:
            lab = byid[sid].get("label")
            if lab:
                s = byid[sid]
                t0 = c["out"] + max(0.0, s["start"] - c["src_start"])
                labels.append(t0)
                ev.append(r"Dialogue: 2,%s,%s,Label,,0,0,0,,{\fad(200,300)\blur0.4}%s" % (ts(t0), ts(t0 + S["label_dur"]), wrap(lab, S["caption_font"], S["label_size"])))
    return hdr + "\n".join(ev) + "\n", labels, hd


def render(project, project_dir, out_path, on_progress=None, music=None, music_db=-22):
    pdir = Path(project_dir)
    style = {**DEFAULT_STYLE, **project.get("style", {})}
    src = pdir / "proxy.mp4"
    audio = Audio(pdir / "audio16k.wav")
    clips = plan_clips(project, audio)
    if not clips:
        raise RuntimeError("Nothing to render: every sentence is cut.")
    work = Path(tempfile.mkdtemp(prefix="render_", dir=pdir))
    segs, timeline, tout = [], [], 0.0
    for i, c in enumerate(clips):
        # Every piece is a whole number of frames, and its audio is cut to exactly that length.
        # Before, the picture rounded to frames but the sound didn't, so the voice crept ahead of the
        # lips a little at every cut (a third of a second by the end of a 12-cut video).
        n = max(1, round((c["src_end"] - c["src_start"]) * FPS))
        dv = n / FPS
        ns = n * 48000 // FPS
        # start_time=0: otherwise fps sometimes starts on the second frame slot, making that piece one frame
        # too long and pushing the picture behind the sound after it (seen on the Mac, 4 of 12 cuts).
        # PCM audio in the pieces: AAC pieces each carry encoder delay, which nibbles the first and last
        # syllable at every join. Tiny fades sit in the silence padding, so no word is touched.
        fn = work / f"seg{i:03d}.mov"
        af = (f"aresample=48000,apad,atrim=end_sample={ns},"
              f"afade=t=in:d=0.012,afade=t=out:st={max(dv - 0.025, 0):.3f}:d=0.025")
        subprocess.run([ffmpeg_bin(), "-v", "error", "-y", "-ss", f"{c['src_start']:.3f}", "-t", f"{dv + 0.25:.3f}",
                        "-i", str(src), "-vf", f"fps={FPS}:start_time=0,setsar=1", "-frames:v", str(n), "-af", af] +
                       video_encoder_args("proxy") +
                       ["-pix_fmt", "yuv420p", "-c:a", "pcm_s16le", "-ar", "48000", "-ac", "2", str(fn)], check=True)
        dur = dv
        segs.append(fn)
        timeline.append({**c, "out": tout, "dur": dur})
        tout += dur
        if on_progress:
            on_progress(0.45 * (i + 1) / len(clips))
    (work / "list.txt").write_text("".join(f"file '{s.as_posix()}'\n" for s in segs))
    cut = work / "cut.mov"
    subprocess.run([ffmpeg_bin(), "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", str(work / "list.txt"),
                    "-c", "copy", str(cut)], check=True)

    hook = project.get("hook", {})
    fonts = FONTS.as_posix().replace(":", r"\:")
    # "text behind me": find Cole in the title frames so she can be laid back over the title
    masks = None
    if hook.get("text") and hook.get("behind"):
        masks = segment.person_masks(pdir, src, timeline, float(hook.get("dur", 4.0)))
    ass, labels, hook_dur = build_ass(project, timeline, tout, style, include_title=not masks)
    (work / "subs.ass").write_text(ass)
    inputs = ["-i", str(cut)]
    fc = [f"[0:v]{style['grade'] or 'null'}[v0]"]
    cur, k = "v0", 0
    if masks:
        k += 1
        inputs += ["-framerate", str(FPS), "-i", str(masks / "m%04d.png")]
        (work / "title.ass").write_text(build_title_ass(project, style))
        tpath = (work / "title.ass").as_posix().replace(":", r"\:")
        tb = T.behind_start(hook, style)
        pfade = f",fade=t=in:st={tb:.2f}:d={T.BEHIND_FADE}:alpha=1" if tb > 0 else ""
        fc += [f"[v0]split=2[vb][vp]",
               f"[vb]ass='{tpath}':fontsdir='{fonts}'[vt]",
               f"[vp]trim=end={hook_dur:.3f},setpts=PTS-STARTPTS[vpt]",
               f"[{k}:v]format=rgba,alphaextract,scale={W}:{H}:flags=bicubic[mk]",
               f"[vpt][mk]alphamerge{pfade}[pers]",
               f"[vt][pers]overlay=0:0:eof_action=pass[vbh]"]
        cur = "vbh"
    accents = []
    if style.get("accents"):
        stk = style.get("accent_sticker", "star4")
        if project.get("hook", {}).get("text"):
            accents.append((0.0, hook_dur, stk, 90, 960, style["hook_y"] + 50))
        accents += [(t, t + style["label_dur"], stk, 50, W // 2, style["label_y"] - 40) for t in labels]
    for (st, en, name, sz, x, y) in accents:
        k += 1
        inputs += ["-loop", "1", "-framerate", str(FPS), "-t", f"{tout:.2f}", "-i", str(STICKERS / f"{name}.png")]
        fc.append(f"[{k}:v]scale={sz}:-1,format=rgba,rotate='0.25*sin(t*1.4)':c=none:ow='hypot(iw,ih)':oh=ow,"
                  f"fade=t=in:st={st:.2f}:d=0.2:alpha=1,fade=t=out:st={max(en - 0.25, st):.2f}:d=0.25:alpha=1[s{k}]")
        fc.append(f"[{cur}][s{k}]overlay=x={x}-w/2:y='{y}-h/2+6*sin(t*2)':enable='between(t,{st:.2f},{en:.2f})'[o{k}]")
        cur = f"o{k}"
    # Photo / screenshot cards slide in beside Cole while she talks about them (drawn under the captions).
    sid_out = sentence_out_times(project, timeline)
    for card in project.get("cards", []):
        cd = C.card_defaults(card)
        f = pdir / "media" / str(cd.get("file", ""))
        if not f.is_file() or cd.get("sid") not in sid_out:
            continue
        st = sid_out[cd["sid"]] + 0.15
        en = min(st + float(cd["dur"]), tout - 0.05)
        if en <= st + 0.4:
            continue
        png = work / f"card_{cd.get('id', k)}.png"
        cw, ch = C.render_card(f, png, cd["width"], cd["frame"], cd["tilt"])
        k += 1
        inputs += ["-loop", "1", "-framerate", str(FPS), "-t", f"{tout:.2f}", "-i", str(png)]
        fc += C.overlay_filters(k, cur, f"q{k}", cd, cw, ch, st, en)
        cur = f"q{k}"
    # end-of-video buttons: follow + comment prompt
    for (png, cw, ch, cd, st, en) in CTA.items(style, tout, work):
        k += 1
        inputs += ["-loop", "1", "-framerate", str(FPS), "-t", f"{tout:.2f}", "-i", str(png)]
        fc += C.overlay_filters(k, cur, f"b{k}", cd, cw, ch, st, en)
        cur = f"b{k}"
    ass_path = (work / "subs.ass").as_posix().replace(":", r"\:")
    fc.append(f"[{cur}]ass='{ass_path}':fontsdir='{fonts}'[vout]")
    # Audio: voice leveled for phones. Optional music bed sits quietly under it and dips further while Cole talks.
    voice = "aformat=sample_rates=48000:channel_layouts=stereo"
    if music and Path(music).exists():
        k += 1
        inputs += ["-stream_loop", "-1", "-i", str(music)]
        fade = max(tout - 1.5, 0)
        fc.append(f"[0:a]{voice},asplit=2[vo][sc]")
        fc.append(f"[{k}:a]{voice},volume={music_db}dB,afade=t=in:d=0.8,afade=t=out:st={fade:.2f}:d=1.5[mu]")
        fc.append("[mu][sc]sidechaincompress=threshold=0.02:ratio=6:attack=15:release=350[duck]")
        fc.append("[vo][duck]amix=inputs=2:duration=first:normalize=0,loudnorm=I=-14:TP=-1.5:LRA=11[aout]")
    else:
        fc.append(f"[0:a]{voice},loudnorm=I=-14:TP=-1.5:LRA=11[aout]")
    (work / "fc.txt").write_text(";\n".join(fc))
    cmd = [ffmpeg_bin(), "-v", "error", "-y"] + inputs + filter_script_args(work / "fc.txt") + [
           "-map", "[vout]", "-map", "[aout]"] + video_encoder_args("final") + \
          ["-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-movflags", "+faststart",
           "-shortest", str(out_path)]
    run_with_progress(cmd, tout, (lambda p: on_progress(0.45 + 0.55 * p)) if on_progress else None)
    (pdir / "last_timeline.json").write_text(json.dumps({"total": tout, "clips": timeline}, indent=1))
    for f in work.iterdir():
        f.unlink()
    work.rmdir()
    return {"duration": tout, "cuts": len(clips), "timeline": timeline, "behind": bool(masks),
            "title_end": hook_dur if hook.get("text") else 0.0}


def edit_notes(project, info, out_path, music=None):
    """Plain-words notes saved next to every export: what was kept, what was cut and why."""
    byid = {s["id"]: s for s in project["sentences"]}
    kept = [byid[i] for i in project["order"] if byid[i]["keep"]]
    cut = [s for s in project["sentences"] if not s["keep"]]
    st = {**DEFAULT_STYLE, **project.get("style", {})}
    why = {"retake": "retake (kept your last take)", "filler": "filler", "false_start": "false start"}
    L = [f"# {Path(out_path).stem}", "",
         f"- Length: {info['duration']:.1f}s from {project.get('duration', 0):.0f}s raw, {info['cuts']} cuts",
         f"- Hook on screen: {project.get('hook', {}).get('kicker', '')} / {project.get('hook', {}).get('text', '')}".rstrip(" /"),
         f"- Look: {PRESETS.get(st.get('preset'), {}).get('label', 'custom')}, captions {st['caption_case']}",
         f"- Music: {Path(music).name if music else 'none'}", ""]
    if project.get("ai_notes"):
        L += ["## Claude's notes", project["ai_notes"], ""]
    L += ["## Story, in play order"] + [("**HOOK** " if s.get("hook") else "") + (f"[{s['label']}] " if s.get("label") else "") + s["text"] for s in kept]
    if cut:
        L += ["", "## Cut"] + [f"- {s['text']}" + (f" ({why[s['flag']]})" if s.get("flag") in why else "") for s in cut]
    Path(out_path).with_suffix(".md").write_text("\n".join(L) + "\n")
