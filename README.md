# Cole Curates Studio

Private, in-house editor for hook-first TikTok and Instagram Reels. Proprietary to Cole Curates.

Everything runs on your Mac: videos never leave your computer. Only the optional **AI story cut**
sends transcript text (never video) to Claude using your own Anthropic API key.

## What it does (v0.1)

1. **Import** a raw clip (drag and drop, Choose video, or paste a path). It makes a fast working copy and transcribes your words with timings.
2. **Story editor**: your transcript as sentences. Retakes, filler and false starts come pre-crossed out.
   Click a sentence to keep or cut it, pin a sentence as the **hook** (it plays first), add **step labels**, reorder.
3. **AI story cut**: Claude picks the hook, keeps the sentences the story needs, drops rambling, writes the hook text and step labels. Pick a target length.
4. **Live preview** with captions, hook and labels drawn on top.
5. **Look**: hook kicker and headline, caption case, size, height and color, chrome star accents.
6. **Words**: fix mishearings ("chat you pt" → "ChatGPT").
7. **Export** a 1080x1920 MP4 to `~/Movies/Cole Curates Studio/exports`.

Cutting rules: cuts only between sentences (or across pauses longer than 1 second), each cut snapped to the quietest
moment so no word gets clipped, consecutive sentences play straight through.

## Install on your Mac

```bash
git clone https://github.com/colecurates/cole-curates-editor.git ~/cole-curates-editor
cd ~/cole-curates-editor
bash mac/install.sh
```

Needs [Homebrew](https://brew.sh). The script installs ffmpeg and Python, sets everything up, downloads the speech
model once, and puts **Cole Curates Studio** in `~/Applications`. Then open it like any app.

Update later: `cd ~/cole-curates-editor && git pull && bash mac/install.sh`

## Layout

- `engine/`: media (ffmpeg), transcription (faster-whisper), story (sentences, retakes, cut planning), render (captions/hook/labels via libass, chrome accents, loudness), ai (Claude story cut), projects (storage + background jobs)
- `server.py`: local API on 127.0.0.1 + serves the UI
- `app.py`: launcher with a native Mac window (pywebview)
- `ui/`: React + Tailwind + shadcn/ui + SmoothUI. `ui/dist` is prebuilt and committed so the Mac doesn't need Node.
- `assets/`: bundled fonts (OFL / Apache) and the procedurally generated chrome stickers (`engine/stickers.py`)

## Developing

```bash
.venv/bin/python -m uvicorn server:app --port 8765 --reload   # API
cd ui && npm run dev                                            # UI with hot reload (proxies /api)
```
