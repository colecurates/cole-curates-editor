"""Story structure: transcript -> sentences (with retake/filler/unfinished flags) -> ordered clip list for rendering.

Cutting rules (from Cole's feedback, v1 and v0.3):
- a cut only ever happens between whole sentences. Never inside one, except:
    * across dead air longer than ~1.6 s, and
    * at a restart ("I was a planner for my, so for mine, I talked about..."), where the abandoned half is dropped
- sentences Cole abandoned ("it's either gonna be in the language of the,") are dropped, never kept half-finished
- clip edges are found from the audio, not just the transcriber's word times (which often start late and end
  early): each clip starts a little before the first sound and ends after the last sound has faded
- consecutive source sentences play straight through (no cut at all)
"""
import re, difflib, wave
import numpy as np

SENT_V = 2
FILLER = {"okay", "ok", "so", "um", "uh", "yeah", "like", "right", "and"}
# words a finished sentence almost never ends on; ending on one of these + a pause = Cole trailed off
DANGLING = {"the", "a", "an", "of", "to", "and", "but", "or", "so", "my", "your", "our", "their", "his", "her", "is",
            "was", "are", "were", "i", "you", "we", "they", "its", "it's", "for", "in", "on", "at", "with", "that",
            "this", "be", "been", "being", "do", "i've", "i'm", "gonna", "wanna", "kinda", "because", "if", "when",
            "what", "how", "about", "from", "as", "just", "really", "very", "more", "than", "then", "can", "could",
            "would", "will", "should", "by", "into", "there", "which", "who", "um", "uh", "like", "some", "any"}
STOP = FILLER | DANGLING | {"me", "it", "get", "got", "go", "have", "has", "had", "know", "all", "up", "out", "not"}


def _norm(text):
    return re.sub(r"[^a-z' ]", "", text.lower()).split()


def _content(ws):
    return [w for w in ws if w not in STOP and len(w) > 2]


def _stem(w):
    for suf in ("ing", "ed", "es", "s"):
        if len(w) > len(suf) + 3 and w.endswith(suf):
            return w[:-len(suf)]
    return w


def _overlap(t, u):
    a, b = {_stem(x) for x in _content(t)}, {_stem(x) for x in _content(u)}
    return len(a & b) / len(a) if a else 0.0


def _ends_sentence(text):
    return bool(re.search(r"[.?!]['\"]?$", text.strip()))


def inner_restarts(words, i0, i1):
    """Restarts inside one sentence: '...a social media planner for my, so for mine, I talked about...'.
    Returns [[first, last]] word ranges to skip. Conservative: the same 3 words must come back within 20 words,
    and the abandoned part must end on a dangling word (for my / of the / I) right before a comma or a pause."""
    norm = [re.sub(r"[^a-z']", "", words[i]["w"].lower()) for i in range(i0, i1 + 1)]
    skips, a = [], 0
    while a < len(norm) - 3:
        found = None
        tri = norm[a:a + 3]
        if any(t and t not in FILLER for t in tri):
            for b in range(a + 3, min(a + 21, len(norm) - 2)):
                if norm[b:b + 3] == tri:
                    prev = words[i0 + b - 1]
                    pause = words[i0 + b]["s"] - prev["e"]
                    if norm[b - 1] in DANGLING and (prev["w"].endswith(",") or pause >= 0.3):
                        found = b
                    break
        if found is not None:
            skips.append([i0 + a, i0 + found - 1])
            a = found
        else:
            a += 1
    return skips


def build_sentences(words, max_gap=0.8):
    groups, cur = [], []
    for i, w in enumerate(words):
        if cur and w["s"] - words[cur[-1]]["e"] > max_gap:
            groups.append(cur); cur = []
        cur.append(i)
        if _ends_sentence(w["w"]):
            groups.append(cur); cur = []
    if cur:
        groups.append(cur)
    sents = []
    for k, g in enumerate(groups):
        skip = inner_restarts(words, g[0], g[-1])
        skipped = {i for a, b in skip for i in range(a, b + 1)}
        text = " ".join(words[i]["w"] for i in g if i not in skipped)
        sents.append({"id": f"s{k}", "w0": g[0], "w1": g[-1], "start": words[g[0]]["s"], "end": words[g[-1]]["e"],
                      "text": text, "flag": None, "keep": True, "label": None, "skip": skip})
    flag_sentences(sents)
    return sents


def flag_sentences(sents):
    for i, s in enumerate(sents):
        s["flag"], s["keep"] = None, True
        t = _norm(s["text"])
        if len(t) <= 2 and all(x in FILLER for x in t):
            s["flag"], s["keep"] = "filler", False
            continue
        # retake: a later sentence (within ~30 s) starts the same way, or repeats this short one -> keep the last take
        for j in range(i + 1, min(i + 5, len(sents))):
            u = _norm(sents[j]["text"])
            if sents[j]["start"] - s["end"] > 30:
                break
            k = min(len(t), len(u), 6)
            core = [x for x in t if x not in FILLER]
            contained = len(t) <= 8 and len(core) >= 2 and \
                sum(1 for x in core if x in u[:len(t) + 3]) / len(core) >= 0.75
            ratio = difflib.SequenceMatcher(None, t[:k], u[:k]).ratio() if k >= 2 else 0
            if ratio > 0.75 or contained or (k >= 4 and ratio > 0.6 and _overlap(t, u) >= 0.6):
                s["flag"], s["keep"] = "retake", False
                break
        if s["flag"]:
            continue
        # unfinished: no end punctuation, Cole paused, and it either trails off on a dangling word or
        # the next few sentences say the same thing again
        if not _ends_sentence(s["text"]) and i + 1 < len(sents):
            last = t[-1] if t else ""
            mine = set(_content(t))
            later = set(w for n in range(i + 1, min(i + 4, len(sents))) for w in _content(_norm(sents[n]["text"])))
            overlap = len(mine & later) / len(mine) if mine else 0
            if last in DANGLING or overlap >= 0.4 or len(t) <= 5:
                s["flag"], s["keep"] = "unfinished", False
    return sents


def migrate(project):
    """Re-flag sentences made by older versions (same split, better flags). Cole's own keep/drop choices stay."""
    if project.get("sent_v", 1) >= SENT_V or not project.get("sentences") or "transcript" not in project:
        return False
    words = project["transcript"]["words"]
    old = {s["id"]: (s.get("flag"), s.get("keep")) for s in project["sentences"]}
    fresh = [dict(s) for s in project["sentences"]]
    for s in fresh:
        s["skip"] = inner_restarts(words, s["w0"], s["w1"])
        skipped = {i for a, b in s["skip"] for i in range(a, b + 1)}
        s["text"] = " ".join(words[i]["w"] for i in range(s["w0"], s["w1"] + 1) if i not in skipped)
    flag_sentences(fresh)
    ai_cut = bool(project.get("ai_notes")) or project.get("order") != [s["id"] for s in project["sentences"]]
    for s in fresh:
        oflag, okeep = old[s["id"]]
        s["label"] = next((x.get("label") for x in project["sentences"] if x["id"] == s["id"]), None)
        untouched = okeep == (oflag is None)
        if not untouched:
            s["keep"] = okeep                      # Cole (or the AI cut) decided: leave it
        elif s["keep"] and ai_cut:
            s["keep"] = okeep                      # don't bring back what an AI cut dropped
    project["sentences"] = fresh
    project["sent_v"] = SENT_V
    return True


class Audio:
    def __init__(self, wav_path):
        wf = wave.open(str(wav_path))
        self.sr = wf.getframerate()
        self.a = np.frombuffer(wf.readframes(wf.getnframes()), np.int16).astype(np.float32)
        hop = int(0.01 * self.sr)
        n = len(self.a) // hop
        frames = self.a[:n * hop].reshape(n, hop) if n else np.zeros((1, hop), np.float32)
        self.env = np.sqrt((frames ** 2).mean(axis=1))          # 10 ms energy envelope
        noise = float(np.percentile(self.env, 15)) if n else 0.0
        speech = float(np.percentile(self.env, 70)) if n else 1.0
        self.thr = max(noise * 2.5, speech * 0.06, 1.0)

    def energy(self, t, win=0.03):
        s = self.a[int(max(t, 0) * self.sr):int((max(t, 0) + win) * self.sr)]
        return float(np.sqrt((s ** 2).mean())) if len(s) else 0.0

    def _e(self, t):
        i = int(t * 100)
        return float(self.env[i]) if 0 <= i < len(self.env) else 0.0

    def quietest(self, t0, t1, prefer):
        if t1 - t0 < 0.04:
            return (t0 + t1) / 2
        best = None
        for t in np.arange(t0, t1, 0.01):
            sc = self.energy(t) * (1 + 0.3 * abs(t - prefer))
            if best is None or sc < best[0]:
                best = (sc, float(t))
        return best[1]

    # A word is only over when the audio stays quiet for a while. The gap inside a word ("roof|top",
    # "bath|room") can be 100 ms of near silence, so a cut needs QUIET seconds of quiet in a row. The
    # transcriber's word times are only a hint: it often ends words ~0.3 s early and starts the next
    # word early too, so we search past them.
    QUIET = 0.15
    REACH = 0.7

    def _quiet(self, i):
        return 0 <= i < len(self.env) and self.env[i] <= self.thr

    def _runs(self, i0, i1):
        """Quiet runs [a, b) (frame indices) inside [i0, i1)."""
        out, a = [], None
        for i in range(max(i0, 0), min(i1, len(self.env))):
            if self._quiet(i):
                a = i if a is None else a
            elif a is not None:
                out.append((a, i)); a = None
        if a is not None:
            out.append((a, min(i1, len(self.env))))
        return out

    def clip_end(self, e, next_s=None):
        """Cut point after a line whose last word the transcriber ends at e: in the first real pause after it.
        next_s (the next word's transcriber start) is often early, so a real pause may begin a little after it.
        Without a real pause, never run past the start of the next word: that would play the next (dropped) line."""
        lim = e + self.REACH if next_s is None else min(e + self.REACH, max(next_s + 0.25, e + 0.15))
        soft = lim if next_s is None else min(lim, max(next_s + 0.03, e + 0.08))
        i0, i1, q = int((e - 0.1) * 100), int(lim * 100), int(self.QUIET * 100)
        i_soft = int(soft * 100)
        runs = [(a, b) for a, b in self._runs(i0, i1 + q) if a < i1]   # a run may continue past the window
        long_runs = [(a, b) for a, b in runs if b - a >= q]
        if long_runs:
            a, b = long_runs[0]
            run = (b - a) / 100
            return a / 100 + min(0.15, run * 0.55)   # breathing room, but stay clear of the next sound
        short = [(a, min(b, i_soft)) for a, b in runs if a < i_soft and min(b, i_soft) > a]
        if short:
            a, b = max(short, key=lambda r: (r[1] - r[0], -r[0]))   # no real pause: the biggest gap before the next word
            return (a + b) / 200
        # speech runs straight on: the softest moment between this word and the next one (the transcriber's
        # word end can be a touch late here, so look slightly before it, but prefer points after it)
        rng = range(int((e - 0.03) * 100), max(i_soft, int((e + 0.04) * 100)) + 1)
        k = min(rng, key=lambda i: self._e(i / 100) * (1.3 if i < e * 100 else 1.0))
        return k / 100

    def clip_start(self, s, prev_e=None):
        """Cut point before a line whose first word the transcriber starts at s: just before its first sound.
        A real pause (QUIET) may be found a little earlier; without one, never reach back into the word before
        (that would play the tail of a dropped line). The transcriber's word starts are often a touch early."""
        lo = s - self.REACH if prev_e is None else max(s - self.REACH, min(prev_e - 0.05, s - 0.1))
        i0, i1, q = int(lo * 100), int((s + 0.15) * 100), int(self.QUIET * 100)
        runs = [(a, b) for a, b in self._runs(i0 - q, i1) if b > i0]
        long_runs = [(a, b) for a, b in runs if b - a >= q]
        if long_runs:
            a, b = long_runs[-1]
            return max(b / 100 - min(0.12, (b - a) / 100 * 0.55), 0.0)
        soft_lo = (s - 0.3) if prev_e is None else max(lo, prev_e - 0.03)
        j0, j1 = int(soft_lo * 100), int((s + 0.05) * 100)   # never skip a short first word
        short = [(max(a, j0), min(b, j1)) for a, b in runs if b > j0 and a < j1]
        if short:
            a, b = max(short, key=lambda r: (r[1] - r[0], r[1]))
            return max((a + b) / 200, 0.0)
        # speech runs straight on: the softest moment around the start, leaning early so the first sound stays
        k = min(range(j0, max(j1, j0 + 1) + 1), key=lambda i: self._e(i / 100) * (1.15 if i > s * 100 else 1.0))
        return max(k / 100, 0.0)


def plan_clips(project, audio, pause_cut=None):
    """Ordered list of {src_start, src_end, sids} ready to cut."""
    words = project["transcript"]["words"]
    pause_cut = pause_cut or float(project.get("settings", {}).get("pause_cut", 1.6))
    byid = {s["id"]: s for s in project["sentences"]}
    clips = []
    prev_last = None
    for sid in project["order"]:
        s = byid[sid]
        if not s["keep"]:
            continue
        skipped = {i for a, b in s.get("skip", []) for i in range(a, b + 1)}
        idx = [i for i in range(s["w0"], s["w1"] + 1) if i not in skipped]
        if not idx:
            continue
        groups = [[idx[0]]]
        for i in idx[1:]:
            if i != groups[-1][-1] + 1 or words[i]["s"] - words[groups[-1][-1]]["e"] > pause_cut:
                groups.append([i])
            else:
                groups[-1].append(i)
        for g in groups:
            f, l = g[0], g[-1]
            nxt = words[l + 1]["s"] if l + 1 < len(words) else words[l]["e"] + 1.0
            if prev_last is not None and f == prev_last + 1 and clips and \
                    words[f]["s"] - words[prev_last]["e"] <= pause_cut:
                # source-contiguous with the previous clip: extend, no cut
                clips[-1]["src_end"] = audio.clip_end(words[l]["e"], nxt)
                if sid not in clips[-1]["sids"]:
                    clips[-1]["sids"].append(sid)
            else:
                prev_e = words[f - 1]["e"] if f > 0 else 0.0
                clips.append({"src_start": audio.clip_start(words[f]["s"], prev_e),
                              "src_end": audio.clip_end(words[l]["e"], nxt), "sids": [sid]})
            prev_last = l
    return [c for c in clips if c["src_end"] - c["src_start"] > 0.2]


def default_plan(project):
    project["order"] = [s["id"] for s in project["sentences"]]
    project["sent_v"] = SENT_V
    return project
