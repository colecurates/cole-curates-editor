# Cole Curates Studio

Private, in-house editor for hook-first TikTok and Instagram Reels. Proprietary to Cole Curates.

Everything runs on your Mac: videos never leave your computer. The optional AI features send text only
(plus a few still frames of reference reels you choose to study) to Claude using your own Anthropic API key.

## What it does

1. **Import** a raw clip (drag and drop, Choose video, or paste a path). It makes a fast working copy and transcribes your words with timings.
2. **Story editor**: your transcript as sentences. Retakes, filler and false starts come pre-crossed out.
   Click a sentence to keep or cut it, pin a sentence as the **hook** (it plays first), add **step labels**, reorder.
3. **AI story cut**: Claude picks the hook, keeps the sentences the story needs, drops rambling, writes the hook text and step labels. Pick a target length.
4. **Live preview** with captions, hook and labels drawn on top.
5. **Look**: top label, hook kicker and headline, caption case, size, height and color, optional keyword pop and chrome star accents.
6. **Words**: fix mishearings ("chat you pt" → "ChatGPT").
7. **Export** a 1080x1920 MP4 to `~/Movies/Cole Curates Studio/exports`, with edit notes saved next to it.

### New in v0.7: social media manager
Today (morning to-do list and idea bank), Post (captions for TikTok, Instagram, Facebook, YouTube Shorts and Pinterest, copy and open each upload page), Growth (CSV analytics import, insights, weekly plan), Brand deals (pitch tracker, pitch emails, media kit). Data lives in `social/` and `mediakit/` in the Studio data folder.

### New in v0.6.6: fonts from Cole's Dec 12 reference videos

- **Caption font** (Look tab): Clean (TikTok Sans), Tight & bold (TikTok Sans Black, letters pulled together),
  Rounded bold (Montserrat ExtraBold), Serif (Instrument Serif), Bubbly (DynaPuff). Size adjusts so the letters stay
  about the same size when you switch.
- **Title font** for the Clean title: adds Montserrat, Instrument Serif, Pinyon Script, Imperial Script and DynaPuff.
- **Script words** for Mixed fonts titles: Casual (Pacifico), Formal (Pinyon Script) or Calligraphy (Imperial Script).
- All new fonts are free under the SIL Open Font License (OFL files in `assets/fonts`). Montserrat ExtraBold and
  DynaPuff Bold are static cuts of the variable fonts so the video renderer can use them.

### New in v0.6.4 and v0.6.5

- **Title behind me reads as behind you**: you're in front of the words from the first frame (or pick "after the
  title lands"), and once your Mac has found you, the title is tucked behind the top of your head automatically
  ("Tuck the title behind my head" does it again after you change things).
- **Big word** title style: a small lead line plus one huge word (the place, or the \*starred\* words) made to sit
  behind you.
- Preparing the cut-outs shows progress, a second request can't damage them, and the paused preview shows the
  finished title. Preview accents match the export.

### Fixed in v0.6.2 and v0.6.3

- Exports work on newer ffmpeg (8.x and 9.x, e.g. Homebrew `ffmpeg-full` 9.1), which dropped `-filter_complex_script`
  and refuses a size change going into a fade (pop-in graphics and end buttons).
- Voice stays on your lips: each cut is a whole number of frames and its sound is cut to exactly that length, so the
  audio no longer creeps ahead at every join.
- Title behind me: the title lands in front of you first so it can be read, then you step in front of it.
- End buttons move above or below the caption line, so a caption word never sits on a button.

### New in v0.6

- **Title styles** (Look tab): *Clean*, *Mixed fonts* (bold sans, serif italic and script in one title, words pop in one
  by one; put \*stars\* around the words you want fancy) and *Departure board* (a split-flap board whose tiles flip
  through letters and land on your title).
- **Title behind me**: you stand in front of the words. Your Mac finds you in each title frame with Apple's own person
  segmentation (the Portrait-mode tech), on the computer, nothing uploaded. Works in the preview and the export.
- **End buttons**: a "follow" pill and a comment-prompt bubble pop in over the last few seconds.
  "Write them from my video" fills them in.
- **Post kit** with every export: caption, hashtags, a comment prompt to pin, and a cover image, with copy buttons in
  the Export tab and a `post kit.txt` next to the video. Claude writes it when your key works; a built-in version
  fills in otherwise, so it never blocks a post.
- **Graphics move**: cut-outs sway and bob gently after they pop in (set any card to "Stays still").
- **17 new chrome stickers**: words (omg, booked!, free, POV, part 2, wait for it, obsessed, bestie, budget, SOLD OUT)
  and shapes (heart, star, sparkle, flower, lightning, sun, cloud).
- **Preview matches the export size**: preview text was about a third bigger than the real video. Fixed.
- **Cuts**: when there's no pause between a kept line and a dropped one, the cut no longer runs into the dropped line.

Fonts: Instrument Serif (OFL) joins TikTok Sans and Pacifico.

### New in v0.5

- **Cut-offs fixed at the root**: v0.4 still cut on the transcriber's word times, which usually end a word about
  0.3 s early, so a short dip inside a word ("roof|top", "bath|room") looked like silence. Cuts now need a real pause
  (at least 0.15 s of quiet in the audio) and can't reach into the neighbouring sentence. Checked by re-transcribing
  the export: no word is split at any join.
- **Smarter AI story cut**: it keeps the line a kept sentence leans on, never ends on a setup without its payoff,
  and won't skip whole sections of the story.
- **Seamless preview**: two players take turns, so cuts no longer hitch while you watch.
- **TikTok Sans everywhere** (captions, hook, labels and the app itself), with a soft shadow instead of the white
  outline. Long hooks wrap to fit the frame.
- **"+ graphic" on every kept line** so it's obvious how graphics get added. Nothing pops in unless you add it.
- **Silver chrome look**: 8 chrome stickers (backpack, suitcase, passport, map pin, camera, heart sunglasses, palm
  tree, starfish) lead the Studio pack, plus a chrome conch logo, a 3D chrome "Cole Curates" title and a new Dock icon.
- **More breathing room** across the editor.

Fonts: TikTok Sans and Pacifico are bundled under the SIL Open Font License (see the OFL files next to them).

### New in v0.4 (lessons from Cole's own gift-guide edit)

- **No more mid-sentence cuts**: half-finished sentences ("So you're gonna answer a few,") and restarts inside a
  sentence are left out by default, and every cut is placed in the silence before and after you speak (read from
  the audio, not the transcript's word times). Clips are joined without re-encoding the audio, so no syllables
  get nibbled at the joins. Only pauses over 1.6 s are trimmed.
- **The preview plays the real cut**: what you see is exactly what gets exported.
- **No random pop-ups**: keyword pop, number pop and chrome stars are now off unless you switch them on.
- **Graphics library** (now the "+ graphic" button on any kept line): upload a photo of the real product and the background is
  cut away (Apple's subject lift on macOS 14+, plain-background fallback). It pops in beside your head while you say
  that line and is saved to **Your cut-outs** for next time. The **Studio pack** has 12 emo beach stickers
  (backpack, suitcase, passport, plane, map pin, camera, heart sunglasses, coconut drink, palm tree, chrome conch,
  starfish, chrome star) made with ElevenLabs. Any card can switch between cut-out and framed photo, pop or slide.
- **Top label**: small words that stay up top the whole video, like "backpacker gift guide".

### New in v0.3

- **Trip shot list** (top bar): before a trip, list the places. Each one gets a single capture window: an arrival
  shot, a detail shot and a reaction line, with a framing tip and how many seconds to hold each, plus 3 hooks.
  Film for about two minutes, then put the phone away. Works without an API key (built-in plan); with a key,
  Claude writes shots and hooks for each place in your voice.
- **Send to phone**: one lock-screen-sized card per place, saved to iCloud Drive › Cole Curates › Shot lists
  (or a folder to AirDrop), plus a text copy for Notes.
- **Silver header**: chrome conch logo and 3D silver title, switchable in Settings.

### New in v0.2 (lessons from Cole's reference TikToks)

- **Photo and screenshot cards**: camera button on any sentence. The picture slides in beside you while you say it
  (white, chrome or seafoam frame, left/middle/right, size, height, seconds). iPhone HEIC photos convert automatically.
- **Keyword pop**: chosen words flash bigger in coral (or any accent). Numbers and prices pop on their own.
- **Check words**: the words the transcriber was unsure about, listed before they get burned in.
- **Tell it what to change**: plain-words edits ("make the hook bigger and cut the airport part").
- **Hook lab**: 10 hook rewrites for the one viewer and goal you pick, best one starred.
- **Script coach** (top bar): before filming, rewrite a script up to 12 times for one viewer and one goal.
- **Brand brain** (top bar): About me, Social strategy and Style guide notes that every AI step reads, plus
  **Learn my style**, which studies 3-5 reels you love and writes your own style guide and a matching "My look".
- **One-click looks**: Emo beach, Sunset coral, Caribbean blue, Clean & simple.
- **Music bed**: plays under your voice and dips further whenever you talk.

Cutting rules: cuts only between sentences (or across pauses longer than 1 second), each cut snapped to the quietest
moment so no word gets clipped, consecutive sentences play straight through.

## Install on your Mac

```bash
git clone https://github.com/colecurates/cole-curates-editor.git ~/cole-curates-editor
cd ~/cole-curates-editor
bash mac/install.sh
```

Needs [Homebrew](https://brew.sh). The script installs ffmpeg-full (plain Homebrew ffmpeg can't burn captions) and Python, sets everything up, downloads the speech
model once, and puts **Cole Curates Studio** in `~/Applications`. Then open it like any app.

Update later: `cd ~/cole-curates-editor && git pull && bash mac/install.sh`

## Layout

- `engine/`: media (ffmpeg), transcription (faster-whisper), story (sentences, retakes, cut planning), render (captions/hook/labels/keyword pop via libass, chrome accents, cards, music bed, loudness), cards (photo card frames), ai (story cut, hook lab, revisions, script coach, style guide), brand (brand brain notes), references (learn my style), projects (storage + background jobs)
- `server.py`: local API on 127.0.0.1 + serves the UI
- `app.py`: launcher with a native Mac window (pywebview)
- `ui/`: React + Tailwind + shadcn/ui + SmoothUI. `ui/dist` is prebuilt and committed so the Mac doesn't need Node.
- `assets/`: bundled fonts (OFL / Apache) and the procedurally generated chrome stickers (`engine/stickers.py`)

## Developing

```bash
.venv/bin/python -m uvicorn server:app --port 8765 --reload   # API
cd ui && npm run dev                                            # UI with hot reload (proxies /api)
```
