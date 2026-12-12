"""AI story cut: Claude reads the transcript (text only, never the video) and proposes
which sentences to keep, the opening hook, step labels and hook text."""
from typing import List, Literal, Optional
from pydantic import BaseModel
import anthropic
from . import brand

MODEL = "claude-opus-5-5"

SYSTEM = """You are the story editor for Cole Curates, a travel and lifestyle creator making TikTok and Instagram Reels.
You receive a talking-head transcript split into numbered sentences, with automatic flags (retake, filler, unfinished).
Cole hates being cut off mid-thought more than anything: a viewer must never hear a line that starts or stops in the middle of an idea.

Your job: choose the sentences that tell the story clearly and keep viewers watching.
Rules:
- Open with the strongest payoff or most surprising line as the hook (it may come from later in the video).
- After the hook, keep the remaining sentences in their original order so the story makes sense.
- Keep every sentence a viewer needs to follow the logic. Never keep half of a thought.
- Continuity: if a kept sentence leans on the one before it (starts with "and", "but", "because", "which", "that", picks up
  mid-sentence in lowercase, or says "this"/"that"/"it" about something only the previous sentence names), keep that previous
  sentence too, or drop both.
- Payoffs: if you keep a setup (a problem, a question, "here's what happened", a list intro), keep its payoff. Never end a
  section, or the video, on a setup.
- Sentences flagged [unfinished] trail off; only keep one if the next kept sentence finishes the same thought.
- Don't jump over a whole section in the middle unless what's left still sounds like one connected story.
- End on a payoff or a clear sign-off, never on a stray word.
- Drop retakes (keep the last, cleanest take), rambling, repeated explanations and filler.
- Keep Cole's personality lines (humor, slang, excitement) when they are short.
- Respect the target length; going a little over is better than breaking the story.
- Step labels: short lowercase lines like "step 2 · apply to more than one", only on sentences that start a new step.
- Hook text: one short promise line in sentence case (max 8 words, TikTok-style, no ALL CAPS) plus a short lowercase kicker question. Be accurate: no claims the transcript does not support.
- Pop words: in kept sentences only, pick the few words that carry the meaning (a place, a price, the payoff word). At most one per sentence and skip most sentences; numbers and money pop automatically, so don't list them.
- Card ideas: 2-5 moments where a photo or screenshot beside Cole's head would help the viewer (the app, the listing, the place, the proof). Say exactly what to drop in, in a few words."""


class Label(BaseModel):
    sentence_id: str
    label: str


class PopWord(BaseModel):
    sentence_id: str
    word: str


class CardIdea(BaseModel):
    sentence_id: str
    idea: str


class StoryCut(BaseModel):
    hook_sentence_ids: List[str]
    keep_sentence_ids: List[str]
    labels: List[Label]
    hook_text: str
    hook_kicker: str
    pop_words: List[PopWord]
    card_ideas: List[CardIdea]
    editor_notes: str


def _client(api_key):
    return anthropic.Anthropic(api_key=api_key) if api_key else anthropic.Anthropic()


def _with_brand(system):
    ctx = brand.context()
    return system + ("\n\nCole's own notes. Follow them; they override the defaults above:\n" + ctx if ctx else "")


def _parse(client, system, content, fmt, effort="high"):
    resp = client.messages.parse(
        model=MODEL, max_tokens=16000, system=system, output_config={"effort": effort},
        messages=[{"role": "user", "content": content}], output_format=fmt,
    )
    if resp.stop_reason == "refusal":
        raise RuntimeError("Claude declined this request.")
    return resp.parsed_output


def _transcript_lines(project, kept_only=False):
    byid = {s["id"]: s for s in project["sentences"]}
    out = []
    for sid in project["order"]:
        s = byid[sid]
        if kept_only and not s["keep"]:
            continue
        flag = f" [{s['flag']}]" if s.get("flag") else ""
        state = "" if kept_only else (" KEEP" if s["keep"] else " CUT")
        hook = " HOOK" if s.get("hook") else ""
        out.append(f"{s['id']} ({s['start']:.1f}-{s['end']:.1f}s){state}{hook}{flag}: {s['text']}")
    return "\n".join(out)


def story_cut(project, api_key: Optional[str], target_seconds: int = 75):
    client = _client(api_key)
    lines = []
    for s in project["sentences"]:
        flag = f" [{s['flag']}]" if s.get("flag") else ""
        lines.append(f"{s['id']} ({s['start']:.1f}-{s['end']:.1f}s){flag}: {s['text']}")
    user = (f"Target length: about {target_seconds} seconds.\n"
            f"Total raw length: {project['duration']:.0f} seconds.\n\nTranscript:\n" + "\n".join(lines) +
            "\n\nReturn the hook sentence ids (1-3, in play order), the ids to keep after the hook "
            "(original order), step labels, hook text and kicker, pop words, card ideas, and one or two sentences "
            "of notes for Cole.")
    cut: StoryCut = _parse(client, _with_brand(SYSTEM), user, StoryCut)
    ids = {s["id"] for s in project["sentences"]}
    hook = [i for i in cut.hook_sentence_ids if i in ids]
    keep = [i for i in cut.keep_sentence_ids if i in ids and i not in hook]
    original = [s["id"] for s in project["sentences"]]
    keep.sort(key=original.index)
    keepset = set(hook) | set(keep)
    # safety net: a kept line that picks up mid-sentence (lowercase start, previous line ends on a comma)
    # brings its lead-in back, so nothing starts in the middle of a thought
    byid = {s["id"]: s for s in project["sentences"]}
    for k, sid in enumerate(original[1:], 1):
        prev = byid[original[k - 1]]
        cur = byid[sid]
        if sid in keepset and sid not in hook and prev["id"] not in keepset and cur["text"][:1].islower() \
                and prev["text"].rstrip().endswith(",") and prev.get("flag") not in ("retake", "filler", "unfinished"):
            keep.append(prev["id"])
            keepset.add(prev["id"])
    keep.sort(key=original.index)
    rest = [i for i in original if i not in keepset]
    project["order"] = hook + keep + rest
    labels = {l.sentence_id: l.label for l in cut.labels}
    for s in project["sentences"]:
        s["keep"] = s["id"] in keepset
        s["label"] = labels.get(s["id"])
        s["hook"] = s["id"] in hook
    project["hook"] = {**project.get("hook", {}), "text": cut.hook_text, "kicker": cut.hook_kicker}
    project["ai_notes"] = cut.editor_notes
    project["emphasis"] = pop_word_indices(project, [(p.sentence_id, p.word) for p in cut.pop_words if p.sentence_id in keepset])
    project["card_ideas"] = [{"sid": c.sentence_id, "idea": c.idea} for c in cut.card_ideas if c.sentence_id in keepset]
    return project


def _norm(w):
    return "".join(ch for ch in w.lower() if ch.isalnum() or ch == "'")


def pop_word_indices(project, picks):
    """Map (sentence_id, word) picks to transcript word indices (first match inside that sentence)."""
    words = project.get("transcript", {}).get("words", [])
    byid = {s["id"]: s for s in project["sentences"]}
    out = []
    for sid, word in picks:
        s = byid.get(sid)
        target = _norm(word.split()[0]) if word.strip() else ""
        if not s or not target:
            continue
        for i in range(s["w0"], min(s["w1"], len(words) - 1) + 1):
            if _norm(words[i]["w"]) == target:
                out.append(i)
                break
    return sorted(set(out))


# ---------- Hook lab: rewrite the hook 10 times for the one viewer you want ----------
HOOK_SYSTEM = """You write on-screen hooks for Cole Curates (travel + lifestyle TikTok and Reels, "emo beach" vibe).
A hook is what shows in the first 2-3 seconds: a short headline in sentence case (max 8 words, TikTok-style, no ALL CAPS) and a lowercase kicker.
Work like this: write a first version, then rewrite it again and again. Each rewrite must be better than the one
before for the exact viewer and goal given, and you say in a few words what you changed and why.
Stay true to what the video actually says: no promises the transcript can't back up, no clickbait lies.
Sound like Cole (casual, a little swag), not like an ad."""


class HookIdea(BaseModel):
    headline: str
    kicker: str
    opening_sentence_id: Optional[str]
    what_changed: str


class HookLab(BaseModel):
    rewrites: List[HookIdea]
    best_index: int


def hook_lab(project, api_key, viewer: str, goal: str, rounds: int = 10):
    user = (f"Viewer this video is for: {viewer or '(use the social strategy notes)'}\n"
            f"Goal for this video: {goal}\nNumber of rewrites: {rounds}\n\n"
            f"Current hook: {project.get('hook', {}).get('text', '')} / {project.get('hook', {}).get('kicker', '')}\n\n"
            "Video, in its current play order (KEEP = in the edit):\n" + _transcript_lines(project) +
            "\n\nFor each rewrite also pick which sentence id should play first, if a different one would hook harder "
            "(or null to keep the current opening). best_index is the 0-based index of the strongest rewrite.")
    out: HookLab = _parse(_client(api_key), _with_brand(HOOK_SYSTEM), user, HookLab)
    ids = {s["id"] for s in project["sentences"]}
    ideas = [{**i.model_dump(), "opening_sentence_id": i.opening_sentence_id if i.opening_sentence_id in ids else None}
             for i in out.rewrites]
    return {"ideas": ideas, "best": max(0, min(out.best_index, len(ideas) - 1)) if ideas else 0}


# ---------- Plain-words edits: "make the hook bigger", "cut the part about the airport" ----------
REVISE_SYSTEM = """You are Cole's video editor. Cole gives edit notes in plain words. Turn each note into concrete changes
to the edit and nothing more: change only what the note asks for. Video is 1080x1920; y values are pixels from the top.
If a note can't be done with the controls you have, say so in the summary instead of guessing."""

LookKey = Literal["caption_size", "caption_y", "caption_case", "caption_color", "hook_size", "hook_y", "hook_color",
                  "kicker_size", "kicker_color", "label_size", "label_y", "label_dur", "accents", "accent_sticker",
                  "preset", "pop", "pop_color", "pop_numbers"]


class LookChange(BaseModel):
    key: LookKey
    value: str


class Revision(BaseModel):
    summary: str
    look_changes: List[LookChange]
    hook_headline: Optional[str]
    hook_kicker: Optional[str]
    hook_seconds: Optional[float]
    hook_sentence_ids: Optional[List[str]]
    keep_sentence_ids: List[str]
    cut_sentence_ids: List[str]
    labels: List[Label]


def revise(project, api_key, note, style, presets, ranges):
    look = {k: style.get(k) for k in LookKey.__args__ if k in style}
    user = (f"Cole's note: {note}\n\nCurrent look: {look}\nNumber ranges: {ranges}\n"
            f"Presets: {list(presets)}. Stickers: star4, star, sparkle, shell, swirl. caption_case: lower | upper | as_said.\n"
            f"Hook now: {project.get('hook')}\n\nSentences in play order:\n" + _transcript_lines(project) +
            "\n\nOnly list sentence ids whose keep/cut state should change. hook_sentence_ids: the new opening "
            "sentences in play order, or null to leave the opening alone. labels: only new or changed step labels "
            "(empty label text removes one). Leave hook fields null unless the note is about the hook.")
    return _parse(_client(api_key), _with_brand(REVISE_SYSTEM), user, Revision, effort="medium")


# ---------- Learn my style: write style.md from measured reference reels ----------
STYLE_SYSTEM = """You study reference reels for Cole Curates and write Cole's OWN editing style guide.
Take inspiration, don't copy: never reuse their shots, exact text, logos, names or brand elements.
Translate what works (pacing, hook structure, caption treatment, graphics density, color energy) into rules for
Cole's look: "emo beach" = bright seafoam, coral and Caribbean blue with dark 3D chrome stars, swirls and shells.
Write style.md in plain words with exact values (seconds, words per second, pixel sizes, hex colors), sections:
Hook (first 3 seconds), Pacing & cuts, Captions, Graphics & stickers, Color, Music & sound, Story structure, Don'ts.
Also return matching numbers for the app's Look controls."""


class LookValues(BaseModel):
    caption_case: Literal["lower", "upper", "as_said"]
    caption_size: int
    caption_y: int
    caption_color: str
    hook_size: int
    hook_y: int
    kicker_color: str
    hook_seconds: float
    label_dur: float
    accent_sticker: Literal["star4", "star", "sparkle", "shell", "swirl"]


class StyleGuide(BaseModel):
    style_md: str
    look: LookValues


def write_style_guide(studies, brand_ctx, api_key):
    content = []
    for n, st in enumerate(studies, 1):
        facts = {k: v for k, v in st.items() if k not in ("frames", "file")}
        content.append({"type": "text", "text": f"REFERENCE REEL {n}: measurements\n{facts}\nFrames (seconds into the reel):"})
        for t, b64 in st["frames"]:
            content.append({"type": "text", "text": f"t={t}s"})
            content.append({"type": "image", "source": {"type": "base64", "media_type": "image/jpeg", "data": b64}})
    content.append({"type": "text", "text": ("Cole's current notes:\n" + brand_ctx if brand_ctx else "Cole has no notes yet.") +
                    "\n\nCaption y is the center of the caption line in pixels (0-1920). Hook y is the top of the hook "
                    "block. Sizes are font pixels on a 1080-wide frame. Now write the guide."})
    out: StyleGuide = _parse(_client(api_key), STYLE_SYSTEM, content, StyleGuide)
    return {"style_md": out.style_md, "look": out.look.model_dump()}


# ---------- Script coach: rewrite a script many times for one viewer and one goal (before filming) ----------
SCRIPT_SYSTEM = """You are the script coach for Cole Curates (travel + lifestyle TikTok and Reels, "emo beach" vibe).
Cole pastes a rough script or idea for a talking-to-camera video. Rewrite it again and again. Each version must be
better than the one before for the exact viewer and goal given, and you say in a few words what you changed and why.
Rules for every version:
- The first line is the spoken hook: it has to stop the scroll in under 3 seconds. Lead with the payoff, a tension or a
  specific number, not with "hey guys" or context.
- Written to be spoken: short sentences, Cole's casual voice with a little swag, no ad-speak, no hashtags.
- One idea per video, a clear payoff, and an ending that serves the goal (shares: something worth sending to a friend;
  saves: a list or steps to come back to; follows: a reason to see the next one; comments: a real question;
  bookings/DMs: a low-pressure invite to message Cole Curates).
- 30 to 60 seconds spoken (about 80 to 160 words) unless the goal clearly needs more.
- Stay true to Cole's facts. Never invent prices, places, numbers or results; mark anything Cole should fill in as [like this]."""


class ScriptVersion(BaseModel):
    hook_line: str
    script: str
    what_changed: str


class ScriptCoach(BaseModel):
    versions: List[ScriptVersion]
    best_index: int
    on_screen_hook: str
    filming_tips: List[str]


def script_coach(script: str, viewer: str, goal: str, api_key, rounds: int = 10):
    user = (f"Viewer this video is for: {viewer or '(use the social strategy notes)'}\n"
            f"Goal for this video: {goal}\nNumber of versions: {rounds}\n\n"
            f"Cole's script or idea:\n{script}\n\n"
            "best_index is the 0-based index of the strongest version. on_screen_hook is the short sentence-case text to "
            "show in the first seconds of the best version (max 8 words). filming_tips: 2-4 short, specific tips for "
            "filming the best version (delivery, b-roll or screenshots to grab).")
    out: ScriptCoach = _parse(_client(api_key), _with_brand(SCRIPT_SYSTEM), user, ScriptCoach)
    vs = [v.model_dump() for v in out.versions]
    return {"versions": vs, "best": max(0, min(out.best_index, len(vs) - 1)) if vs else 0,
            "on_screen_hook": out.on_screen_hook, "filming_tips": out.filming_tips}


# ---------- Trip shot list: capture in short windows so Cole can stay in the moment ----------
TRIP_SYSTEM = """You plan shot lists for Cole Curates (travel + lifestyle TikTok and Reels, "emo beach" vibe).
Cole's problem is not editing, it's capture: filming during an experience ruins the moment. So every place gets ONE
short capture window: three clips, about two minutes, then the phone goes away and Cole just enjoys it.

For each location write exactly three shots, in this order:
1. arrival: establish the place in motion (walking in, the first look, the door opening, the view appearing).
2. detail: one close-up that makes a viewer feel it (texture, food, sand, a sign, hands, light on water).
3. reaction: Cole's honest face or voice. Give the exact short line to say to camera, in Cole's words, about how it feels.
Each shot: what to film in at most 12 words, a one-line framing tip a phone shooter can follow with no tripod, no setup
and no retakes, and how many seconds to hold it (3 to 10).
Then three hooks for a video from that place: spoken opening lines in Cole's casual voice with a little swag, specific
to the place, each a different angle (a surprise, a mistake to avoid, a feeling or a price/number). No hashtags, no ad-speak.
Never invent facts, prices or names. If a hook needs something only Cole will know, write it as [like this]."""


class TripShot(BaseModel):
    kind: Literal["arrival", "detail", "reaction"]
    shot: str
    tip: str
    seconds: int


class TripLocation(BaseModel):
    name: str
    shots: List[TripShot]
    hooks: List[str]


class TripPlan(BaseModel):
    locations: List[TripLocation]
    reminder: str


def trip_shots(trip_name: str, locations: List[dict], vibe: str, api_key):
    lines = "\n".join(f"{i + 1}. {l['name']}" + (f" ({l['note']})" if l.get("note") else "")
                      for i, l in enumerate(locations))
    user = (f"Trip: {trip_name or '(untitled)'}\nWhat this trip is about / who the videos are for: "
            f"{vibe or '(use the social strategy notes)'}\n\nLocations, in order:\n{lines}\n\n"
            "Return one entry per location in the same order, keeping each location's name as written. "
            "reminder: one short, warm line Cole sees before each window (about staying present).")
    out: TripPlan = _parse(_client(api_key), _with_brand(TRIP_SYSTEM), user, TripPlan, effort="medium")
    return out.model_dump()
