"""AI story cut: Claude reads the transcript (text only, never the video) and proposes
which sentences to keep, the opening hook, step labels and hook text."""
from typing import List, Optional
from pydantic import BaseModel
import anthropic

MODEL = "claude-opus-5-5"

SYSTEM = """You are the story editor for Cole Curates, a travel and lifestyle creator making TikTok and Instagram Reels.
You receive a talking-head transcript split into numbered sentences, with automatic flags (retake, filler, false_start).

Your job: choose the sentences that tell the story clearly and keep viewers watching.
Rules:
- Open with the strongest payoff or most surprising line as the hook (it may come from later in the video).
- After the hook, keep the remaining sentences in their original order so the story makes sense.
- Keep every sentence a viewer needs to follow the logic. Never keep half of a thought.
- Drop retakes (keep the last, cleanest take), rambling, repeated explanations and filler.
- Keep Cole's personality lines (humor, slang, excitement) when they are short.
- Respect the target length; going a little over is better than breaking the story.
- Step labels: short lowercase lines like "step 2 · apply to more than one", only on sentences that start a new step.
- Hook text: one short uppercase promise line (max 8 words) plus a short lowercase kicker question. Be accurate: no claims the transcript does not support."""


class Label(BaseModel):
    sentence_id: str
    label: str


class StoryCut(BaseModel):
    hook_sentence_ids: List[str]
    keep_sentence_ids: List[str]
    labels: List[Label]
    hook_text: str
    hook_kicker: str
    editor_notes: str


def story_cut(project, api_key: Optional[str], target_seconds: int = 75):
    client = anthropic.Anthropic(api_key=api_key) if api_key else anthropic.Anthropic()
    lines = []
    for s in project["sentences"]:
        flag = f" [{s['flag']}]" if s.get("flag") else ""
        lines.append(f"{s['id']} ({s['start']:.1f}-{s['end']:.1f}s){flag}: {s['text']}")
    user = (f"Target length: about {target_seconds} seconds.\n"
            f"Total raw length: {project['duration']:.0f} seconds.\n\nTranscript:\n" + "\n".join(lines) +
            "\n\nReturn the hook sentence ids (1-3, in play order), the ids to keep after the hook "
            "(original order), step labels, hook text and kicker, and one or two sentences of notes for Cole.")
    resp = client.messages.parse(
        model=MODEL, max_tokens=16000, system=SYSTEM,
        output_config={"effort": "high"},
        messages=[{"role": "user", "content": user}],
        output_format=StoryCut,
    )
    if resp.stop_reason == "refusal":
        raise RuntimeError("Claude declined this request.")
    cut: StoryCut = resp.parsed_output
    ids = {s["id"] for s in project["sentences"]}
    hook = [i for i in cut.hook_sentence_ids if i in ids]
    keep = [i for i in cut.keep_sentence_ids if i in ids and i not in hook]
    original = [s["id"] for s in project["sentences"]]
    keep.sort(key=original.index)
    keepset = set(hook) | set(keep)
    rest = [i for i in original if i not in keepset]
    project["order"] = hook + keep + rest
    labels = {l.sentence_id: l.label for l in cut.labels}
    for s in project["sentences"]:
        s["keep"] = s["id"] in keepset
        s["label"] = labels.get(s["id"])
        s["hook"] = s["id"] in hook
    project["hook"] = {**project.get("hook", {}), "text": cut.hook_text, "kicker": cut.hook_kicker}
    project["ai_notes"] = cut.editor_notes
    return project
