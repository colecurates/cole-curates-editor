"""Story structure: transcript -> sentences (with retake/filler flags) -> ordered clip list for rendering.

Cutting rules (learned from Cole's v1 feedback):
- never cut inside a sentence except across a long pause (default > 1.0 s)
- every cut point is snapped to the quietest moment near the word edge, so no word gets clipped
- consecutive source sentences play straight through (no cut at all)
"""
import re, difflib, wave
import numpy as np

FILLER = {"okay", "ok", "so", "um", "uh", "yeah", "like", "right", "and"}


def _norm(text):
    return re.sub(r"[^a-z' ]", "", text.lower()).split()


def build_sentences(words, max_gap=0.8):
    groups, cur = [], []
    for i, w in enumerate(words):
        if cur and w["s"] - words[cur[-1]]["e"] > max_gap:
            groups.append(cur); cur = []
        cur.append(i)
        if re.search(r"[.?!]$", w["w"]):
            groups.append(cur); cur = []
    if cur:
        groups.append(cur)
    sents = []
    for k, g in enumerate(groups):
        text = " ".join(words[i]["w"] for i in g)
        sents.append({"id": f"s{k}", "w0": g[0], "w1": g[-1], "start": words[g[0]]["s"], "end": words[g[-1]]["e"],
                      "text": text, "flag": None, "keep": True, "label": None})
    # retakes: a sentence whose opening matches a later sentence within ~25 s -> earlier one is the retake
    for i, s in enumerate(sents):
        t = _norm(s["text"])
        if len(t) <= 2 and all(x in FILLER for x in t):
            s["flag"], s["keep"] = "filler", False
            continue
        for j in range(i + 1, min(i + 6, len(sents))):
            u = _norm(sents[j]["text"])
            if sents[j]["start"] - s["end"] > 25:
                break
            k = min(len(t), len(u), 6)
            contained = len(t) <= 8 and sum(1 for x in t if x in u[:len(t) + 3]) / max(len(t), 1) >= 0.75
            if (k >= 2 and difflib.SequenceMatcher(None, t[:k], u[:k]).ratio() > 0.75) or (len(t) >= 2 and contained):
                s["flag"], s["keep"] = "retake", False
                break
        # unfinished thought (no end punctuation and short) is likely a false start
        if s["flag"] is None and not re.search(r"[.?!]$", s["text"]) and len(t) <= 5:
            s["flag"], s["keep"] = "false_start", False
    return sents


class Audio:
    def __init__(self, wav_path):
        wf = wave.open(str(wav_path))
        self.sr = wf.getframerate()
        self.a = np.frombuffer(wf.readframes(wf.getnframes()), np.int16).astype(np.float32)

    def energy(self, t, win=0.03):
        s = self.a[int(t * self.sr):int((t + win) * self.sr)]
        return float(np.sqrt((s ** 2).mean())) if len(s) else 0.0

    def quietest(self, t0, t1, prefer):
        if t1 - t0 < 0.04:
            return (t0 + t1) / 2
        best = None
        for t in np.arange(t0, t1, 0.01):
            sc = self.energy(t) * (1 + 0.3 * abs(t - prefer))
            if best is None or sc < best[0]:
                best = (sc, float(t))
        return best[1]


def plan_clips(project, audio, long_pause=None):
    """Ordered list of {src_start, src_end, sid} ready to cut."""
    words = project["transcript"]["words"]
    long_pause = long_pause or project.get("settings", {}).get("long_pause", 1.0)
    byid = {s["id"]: s for s in project["sentences"]}
    clips = []
    prev_last = None
    for sid in project["order"]:
        s = byid[sid]
        if not s["keep"]:
            continue
        idx = list(range(s["w0"], s["w1"] + 1))
        groups = [[idx[0]]]
        for i in idx[1:]:
            if words[i]["s"] - words[groups[-1][-1]]["e"] > long_pause:
                groups.append([i])
            else:
                groups[-1].append(i)
        for g in groups:
            f, l = g[0], g[-1]
            if prev_last is not None and f == prev_last + 1 and clips and \
                    words[f]["s"] - words[prev_last]["e"] <= long_pause:
                # source-contiguous with the previous clip: extend, no cut
                hi = min((words[l + 1]["s"] + 0.02) if l + 1 < len(words) else words[l]["e"] + 0.6, words[l]["e"] + 0.6)
                clips[-1]["src_end"] = audio.quietest(words[l]["e"] - 0.02, max(hi, words[l]["e"] + 0.05), words[l]["e"] + 0.2)
                clips[-1]["sids"].append(sid)
            else:
                prev_e = words[f - 1]["e"] if f > 0 else 0.0
                next_s = words[l + 1]["s"] if l + 1 < len(words) else words[l]["e"] + 1.0
                lo = max(prev_e, words[f]["s"] - 0.45)
                st = audio.quietest(lo, words[f]["s"] + 0.02, words[f]["s"] - 0.12)
                hi = min(next_s + 0.02, words[l]["e"] + 0.6)
                en = audio.quietest(words[l]["e"] - 0.02, max(hi, words[l]["e"] + 0.05), words[l]["e"] + 0.2)
                clips.append({"src_start": st, "src_end": en, "sids": [sid]})
            prev_last = l
    return [c for c in clips if c["src_end"] - c["src_start"] > 0.2]


def default_plan(project):
    project["order"] = [s["id"] for s in project["sentences"]]
    return project
