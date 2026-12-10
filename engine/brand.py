"""Cole's "brand brain": three plain-text notes every AI step reads.

- about.md     who Cole is, voice, words she uses (and never uses)
- strategy.md  who the videos are for, what to talk about, what each video should achieve
- style.md     the editing style guide (pacing, hooks, captions, graphics, colors) with exact values.
               Written by "Learn my style" from reference reels, then edited by hand.

They live in ~/Movies/Cole Curates Studio/brand/ so they survive app updates.
"""
from .config import DATA_DIR

BRAND_DIR = DATA_DIR / "brand"
DOCS = ("about", "strategy", "style")

STARTERS = {
    "about": "# About me\n\nWho I am, where I travel, how I talk (words and slang I use, words I never use):\n\n",
    "strategy": "# Social strategy\n\nWho I make videos for (the one person watching):\n\nWhat I talk about:\n\n"
                "What every video should do (views, shares, saves, follows):\n\n",
    "style": "# My editing style\n\nUse \"Learn my style\" with 3-5 reels you love, or write it here.\n\n",
}


def read(name):
    f = BRAND_DIR / f"{name}.md"
    return f.read_text() if f.exists() else ""


def write(name, text):
    if name not in DOCS:
        raise ValueError(name)
    BRAND_DIR.mkdir(parents=True, exist_ok=True)
    (BRAND_DIR / f"{name}.md").write_text(text)


def all_docs():
    return {n: read(n) or STARTERS[n] for n in DOCS}


def context():
    """Brand notes formatted for a prompt; empty when Cole hasn't written any yet."""
    parts = []
    for n, title in (("about", "ABOUT COLE"), ("strategy", "SOCIAL STRATEGY"), ("style", "STYLE GUIDE")):
        t = read(n).strip()
        if t and t != STARTERS[n].strip():
            parts.append(f"<{title}>\n{t}\n</{title}>")
    return "\n\n".join(parts)
