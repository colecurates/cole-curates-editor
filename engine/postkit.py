"""Post kit: what you need to actually post, saved next to every export.

- caption (first line is a hook), 4-6 hashtags, a comment prompt viewers can answer in a few words,
  a follow line for the end button, and a cover image (a frame with the title on it).
Claude writes it from the kept transcript (text only) when an API key works; otherwise a built-in
template fills it in from the hook, the top label and the words in the video, so it never blocks a post.
"""
import re, subprocess
from pathlib import Path
from typing import List, Optional
from pydantic import BaseModel

from .config import ffmpeg_bin

TAG_WORDS = [
    (r"world ?packers?", ["#worldpackers", "#workexchange"]), (r"\bsolo\b", ["#solotravel"]),
    (r"backpack", ["#backpacking"]), (r"volunteer", ["#volunteertravel"]), (r"\bhostel", ["#hostellife"]),
    (r"puerto vallarta", ["#puertovallarta"]), (r"mexic", ["#mexicotravel"]), (r"\bbali\b", ["#bali"]),
    (r"budget|cheap|free|save money", ["#budgettravel"]), (r"flight|airport|plane", ["#travelhacks"]),
    (r"\bgift guide|\bpacking list|\bwhat to pack", ["#packingtips"]), (r"hotel|resort", ["#hotelstay"]), (r"event|wedding|party", ["#eventplanning"]),
]
BASE_TAGS = ["#traveltok", "#travelhacks"]


def _kept_text(project):
    byid = {s["id"]: s for s in project.get("sentences", [])}
    return " ".join(byid[i]["text"] for i in project.get("order", []) if i in byid and byid[i].get("keep"))


def _plain(t):
    return re.sub(r"\*", "", t or "").strip()


def template_kit(project):
    hook = project.get("hook", {})
    style = project.get("style", {})
    text = _kept_text(project).lower()
    head = _plain(hook.get("text")) or _plain(style.get("topic")) or project.get("name", "")
    topic = _plain(style.get("topic"))
    same = topic and topic.lower().split()[:3] == head.lower().split()[:3]
    caption = head.rstrip(".!?") + "." + (f" {topic[:1].upper() + topic[1:]}, step by step." if topic and not same else "") + \
        " Save this for when you need it."
    caption = re.sub(r"\bi\b", "I", caption)
    tags = []
    for pat, ts in TAG_WORDS:
        if re.search(pat, text + " " + head.lower()):
            tags += [t for t in ts if t not in tags]
    tags = tags[:5] + ["#traveltok"] if "#traveltok" not in tags[:5] else tags[:6]
    tags += [t for t in BASE_TAGS if t not in tags][:max(0, 4 - len(tags))]
    series = any(s.get("label") for s in project.get("sentences", [])) or "part" in text
    return {"caption": caption, "hashtags": tags,
            "comment_prompt": "where would you go first? tell me in the comments",
            "follow_line": "follow for part 2" if series else "follow for more trips like this",
            "source": "template"}


class PostKit(BaseModel):
    caption: str
    hashtags: List[str]
    comment_prompt: str
    follow_line: str


SYSTEM = """You write the post text for Cole Curates, a travel and event planning creator posting TikToks and Reels.
You get the hook and the kept transcript of one video. Write:
- caption: max 150 characters. First line is a hook that makes people open the comments or save it. Cole's voice: warm,
  a little playful, no corporate words, no ALL CAPS, at most one emoji.
- hashtags: 4-6, a mix of one broad travel tag and specific ones for this video (place, platform, topic). Lowercase.
- comment_prompt: one specific question viewers can answer in a few words (a choice, a place, their own experience).
  Never promise to DM or send anything.
- follow_line: max 5 words, lowercase, for a "follow" button at the end ("follow for part 2" if the story clearly continues).
Only say things the transcript supports."""


def ai_kit(project, api_key):
    from . import ai
    content = f"Hook: {_plain(project.get('hook', {}).get('kicker'))} / {_plain(project.get('hook', {}).get('text'))}\n" \
              f"Top label: {_plain(project.get('style', {}).get('topic'))}\n\nKept transcript:\n{_kept_text(project)[:6000]}"
    out = ai._parse(ai._client(api_key), ai._with_brand(SYSTEM), content, PostKit, effort="medium")
    tags = []
    for t in out.hashtags:
        t = "#" + re.sub(r"[^\w]", "", t.lower())
        if len(t) > 1 and t not in tags:
            tags.append(t)
    return {"caption": out.caption.strip(), "hashtags": tags[:6], "comment_prompt": out.comment_prompt.strip(),
            "follow_line": out.follow_line.strip().lower(), "source": "ai"}


def make(project, api_key: Optional[str]):
    if api_key:
        try:
            return ai_kit(project, api_key)
        except Exception as e:   # no credit, offline, refused: the template still gets the post out
            kit = template_kit(project)
            kit["note"] = f"Claude couldn't write it this time ({type(e).__name__}), so this is the built-in version."
            return kit
    return template_kit(project)


def write_files(kit, mp4, title_end=0.0):
    """<name> post kit.txt and <name> cover.jpg next to the export."""
    mp4 = Path(mp4)
    txt = mp4.with_name(mp4.stem + " post kit.txt")
    txt.write_text(f"{kit['caption']}\n\n{' '.join(kit['hashtags'])}\n\n"
                   f"Comment prompt (pin it as the first comment): {kit['comment_prompt']}\n"
                   f"End button: {kit['follow_line']}\n")
    cover = mp4.with_name(mp4.stem + " cover.jpg")
    t = min(max(title_end * 0.6, 0.8), 2.2) if title_end else 1.0
    subprocess.run([ffmpeg_bin(), "-v", "error", "-y", "-ss", f"{t:.2f}", "-i", str(mp4), "-frames:v", "1",
                    "-q:v", "3", str(cover)], check=False)
    return {"kit_file": str(txt), "cover": str(cover) if cover.exists() else None}
