import { useEffect, useState } from "react"
import { Check, Copy, FolderSearch, ImagePlus, Layers, Music2, Plus, Sparkles, Trash2, Upload, Wand2 } from "lucide-react"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { Slider } from "@/components/ui/slider"
import { Switch } from "@/components/ui/switch"
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs"
import { Textarea } from "@/components/ui/textarea"
import { Progress } from "@/components/ui/progress"
import {
  api, CARD_DEFAULTS, CUTOUT_DEFAULTS, cardAnim, fmt, isCutout, isNumberWord, pickFile, pollJob,
  type BehindStatus, type Card, type CardAnim, type CardFrame, type CardSide, type CheckWord, type Job, type PostKit, type Preset, type Project, type Style, type TitleStyle, type Word,
} from "@/lib/api"
import GraphicsPicker, { cardFromPick } from "./GraphicsPicker"
import { fitHookY, fontR } from "./Titles"
import { SmoothButton, VideoAmbient } from "./shims"
import { cn } from "@/lib/utils"

const CAPTION_COLORS = ["#FFFFFF", "#FFF4B8", "#62E8C4"]
const KICKER_COLORS = ["#62E8C4", "#FF6F61", "#00AAE4", "#FFF4B8"]
const POP_COLORS = ["#FF6F61", "#62E8C4", "#00AAE4", "#FFF4B8"]
const TITLE_LOOKS: [TitleStyle, string, React.ReactNode][] = [
  ["clean", "Clean", <span key="c" style={{ fontFamily: "TikTok Sans Bold", fontSize: 15 }}>Aa title</span>],
  ["mixed", "Mixed fonts", <span key="m" className="whitespace-nowrap" style={{ fontSize: 15 }}><span style={{ fontFamily: "TikTok Sans Black" }}>so </span><span style={{ fontFamily: "Instrument Serif", fontStyle: "italic", fontSize: 18 }}>free </span><span style={{ fontFamily: "Pacifico", color: "var(--seafoam)", fontSize: 12 }}>trip</span></span>],
  ["big", "Big word", <span key="b" className="flex flex-col items-center leading-none"><span style={{ fontFamily: "TikTok Sans Bold", fontSize: 8 }}>my trip to</span><span style={{ fontFamily: "TikTok Sans Black", fontSize: 19 }}>BALI</span></span>],
  ["flap", "Departure board", <span key="f" className="flex gap-[2px]">{"GATE".split("").map((ch, i) => <span key={i} className="flex h-[22px] w-[15px] items-center justify-center rounded-[3px] text-[12px] font-bold text-white" style={{ background: "linear-gradient(#2b3038 50%, #1a1e24 50%)" }}>{ch}</span>)}</span>],
]

// "Title behind me" extras: when you step in front, and tuck the title behind your head (automatic once)
function BehindTools({ project, update }: { project: Project; update: (p: Partial<Project>) => void }) {
  const [b, setB] = useState<BehindStatus | null>(null)
  const hook = project.hook
  useEffect(() => {
    let alive = true, n = 0
    const tick = async () => {
      const s = await api.behind(project.id).catch(() => null)
      if (!alive) return
      if (s) setB(s)
      if ((!s || !s.ready) && s?.available !== false && n++ < 60) setTimeout(tick, 3000)
    }
    tick()
    return () => { alive = false }
  }, [project.id, hook.dur, hook.behind]) // eslint-disable-line react-hooks/exhaustive-deps
  const fit = () => {
    if (!b?.head_y) return
    update({ style: { ...project.style, hook_y: fitHookY(hook, project.style, b.head_y) }, hook: { ...hook, fit_key: `${b.key}:${hook.style ?? "clean"}` } })
  }
  // first time the cut-outs are ready (or the look changes), place the title for you
  useEffect(() => {
    if (b?.ready && b.head_y && hook.fit_key !== `${b.key}:${hook.style ?? "clean"}`) fit()
  }, [b?.key, b?.ready, hook.style]) // eslint-disable-line react-hooks/exhaustive-deps
  return (
    <div className="flex flex-col gap-3 rounded-2xl border border-border p-4">
      <Field label="You step in front">
        <Seg options={[["start", "From the start"], ["after", "After the title lands"]]} value={hook.behind_when ?? "start"}
          onChange={(v) => update({ hook: { ...hook, behind_when: v as "start" | "after" } })} />
      </Field>
      <button onClick={fit} disabled={!b?.head_y}
        className="h-9 rounded-full border border-[var(--seafoam)]/60 text-sm transition hover:bg-[var(--seafoam)]/10 disabled:opacity-40">
        {b?.ready ? "Tuck the title behind my head" : b && !b.available ? "Works in the Mac app" : "Finding you in the video…"}
      </button>
    </div>
  )
}

// fonts from Cole's reference videos (all free, OFL). [font, letter spacing, name]
const CAPTION_FONTS: [string, number, string][] = [
  ["TikTok Sans SemiBold", 0, "Clean"], ["TikTok Sans Black", -3, "Tight & bold"], ["Montserrat ExtraBold", 0, "Rounded bold"],
  ["Instrument Serif", 0, "Serif"], ["DynaPuff Bold", 0, "Bubbly"],
]
const TITLE_FONTS: [string, string][] = [
  ["TikTok Sans Bold", "Clean"], ["Montserrat ExtraBold", "Rounded"], ["Instrument Serif", "Serif"],
  ["Pinyon Script", "Script"], ["Imperial Script", "Calligraphy"], ["DynaPuff Bold", "Bubbly"],
]
// keep the letters about the same size when the font changes (fonts differ in how big a given size looks)
const resize = (size: number, from: string, to: string, lo: number, hi: number) =>
  Math.round(Math.max(lo, Math.min(hi, (size * fontR(to)) / fontR(from))))

function FontGrid({ options, value, onPick, sample }: { options: { font: string; name: string; key: string; spacing?: number }[]; value: string; onPick: (k: string) => void; sample: string }) {
  return (
    <div className="grid grid-cols-3 gap-2">
      {options.map((o) => (
        <button key={o.key} onClick={() => onPick(o.key)}
          className={cn("flex h-[60px] flex-col items-center justify-center gap-0.5 rounded-2xl border px-1 transition",
            value === o.key ? "border-[var(--seafoam)] bg-[var(--seafoam)]/10" : "border-border hover:border-muted-foreground/50")}>
          <span className="max-w-full truncate leading-tight" style={{ fontFamily: o.font, fontSize: 22 / fontR(o.font) * 1.37, letterSpacing: (o.spacing ?? 0) * 0.5 }}>{sample}</span>
          <span className="text-[10px] text-muted-foreground">{o.name}</span>
        </button>
      ))}
    </div>
  )
}

function CtaSection({ project, setStyle }: { project: Project; setStyle: (p: Partial<Style>) => void }) {
  const st = project.style
  const [busy, setBusy] = useState(false)
  const [note, setNote] = useState<string | null>(null)
  const write = async () => {
    setBusy(true); setNote(null)
    try {
      const kit = await api.postkit(project.id)
      setStyle({ cta_on: true, cta_follow: kit.follow_line, cta_comment: kit.comment_prompt })
      setNote(kit.note ?? (kit.source === "ai" ? "Written by Claude from your video." : "Built-in version. Add Claude in Settings for one written from your video."))
    } catch (e) { setNote((e as Error).message) }
    setBusy(false)
  }
  const turnOn = (v: boolean) => {
    if (v && !st.cta_follow && !st.cta_comment) { write(); return }
    setStyle({ cta_on: v })
  }
  return (
    <div className="space-y-3.5 rounded-2xl border border-border p-4">
      <div className="flex items-center justify-between gap-4">
        <div>
          <div className="text-sm font-medium">End buttons</div>
          <div className="text-xs leading-relaxed text-muted-foreground">A follow button and a comment prompt pop in for the last few seconds. Comments are what push a video to more people.</div>
        </div>
        <Switch checked={!!st.cta_on} onCheckedChange={turnOn} />
      </div>
      {!!st.cta_on && (
        <>
          <Field label="Follow button">
            <Input value={st.cta_follow ?? ""} maxLength={32} placeholder="follow for part 2" onChange={(e) => setStyle({ cta_follow: e.target.value })} className="h-8 text-sm" />
          </Field>
          <Field label="Comment prompt">
            <Textarea rows={2} value={st.cta_comment ?? ""} maxLength={90} placeholder="where would you go first?" onChange={(e) => setStyle({ cta_comment: e.target.value })} className="text-sm" />
          </Field>
          <SmoothButton variant="outline" size="sm" className="w-full" loading={busy} onClick={write}><Sparkles /> Write them from my video</SmoothButton>
          {note && <div className="text-[11px] text-muted-foreground">{note}</div>}
        </>
      )}
    </div>
  )
}

function CopyLine({ label, text }: { label: string; text: string }) {
  const [done, setDone] = useState(false)
  return (
    <div className="space-y-1.5">
      <div className="flex items-center justify-between">
        <span className="text-[11px] font-medium uppercase tracking-wider text-muted-foreground">{label}</span>
        <button className="flex items-center gap-1 text-[11px] text-[var(--seafoam)] hover:underline"
          onClick={() => { navigator.clipboard?.writeText(text).then(() => { setDone(true); setTimeout(() => setDone(false), 1500) }) }}>
          {done ? <Check className="size-3" /> : <Copy className="size-3" />} {done ? "copied" : "copy"}
        </button>
      </div>
      <div className="rounded-xl bg-muted/60 px-3 py-2 text-xs leading-relaxed">{text}</div>
    </div>
  )
}

interface Props {
  project: Project
  words: Word[]
  update: (p: Partial<Project>) => void
  onReload: () => Promise<void>
}

export default function StylePanel({ project, words, update, onReload }: Props) {
  return (
    <aside className="flex min-h-0 flex-col border-l border-border/60">
      <Tabs defaultValue="look" className="flex min-h-0 flex-1 flex-col">
        <TabsList className="mx-5 mt-5 grid grid-cols-4">
          <TabsTrigger value="look">Look</TabsTrigger>
          <TabsTrigger value="words">Words</TabsTrigger>
          <TabsTrigger value="media">Media</TabsTrigger>
          <TabsTrigger value="export">Export</TabsTrigger>
        </TabsList>
        <TabsContent value="look" className="min-h-0 flex-1 space-y-7 overflow-y-auto px-5 py-6">
          <LookTab project={project} update={update} />
        </TabsContent>
        <TabsContent value="words" className="min-h-0 flex-1 space-y-7 overflow-y-auto px-5 py-6">
          <WordsTab project={project} words={words} update={update} />
        </TabsContent>
        <TabsContent value="media" className="min-h-0 flex-1 space-y-7 overflow-y-auto px-5 py-6">
          <MediaTab project={project} update={update} />
        </TabsContent>
        <TabsContent value="export" className="min-h-0 flex-1 space-y-6 overflow-y-auto px-5 py-6">
          <ExportTab project={project} onReload={onReload} />
        </TabsContent>
      </Tabs>
    </aside>
  )
}

/* ---------------- Look ---------------- */
function LookTab({ project, update }: { project: Project; update: (p: Partial<Project>) => void }) {
  const st = project.style
  const setStyle = (patch: Partial<Style>) => update({ style: { ...st, ...patch } })
  const setHook = (patch: Partial<Project["hook"]>) => update({ hook: { ...project.hook, ...patch } })
  const [presets, setPresets] = useState<Record<string, Preset>>({})
  const [myLook, setMyLook] = useState<Record<string, unknown> | null>(null)
  useEffect(() => {
    api.presets().then(setPresets).catch(() => {})
    api.brand().then((b) => setMyLook(b.look)).catch(() => {})
  }, [])
  const applyPreset = (key: string) => {
    const { label: _label, ...vals } = presets[key]
    setStyle({ ...vals, preset: key } as Partial<Style>)
  }
  const applyMyLook = () => {
    if (!myLook) return
    const { hook_seconds, ...vals } = myLook as Record<string, unknown> & { hook_seconds?: number }
    update({ style: { ...st, ...vals, preset: "mine" } as Style, ...(hook_seconds ? { hook: { ...project.hook, dur: hook_seconds } } : {}) })
  }

  return (
    <>
      <Field label="One-click looks">
        <div className="flex flex-wrap gap-1.5">
          {myLook && <Chip active={st.preset === "mine"} onClick={applyMyLook}>✦ My look</Chip>}
          {Object.entries(presets).map(([k, p]) => <Chip key={k} active={st.preset === k} onClick={() => applyPreset(k)}>{p.label}</Chip>)}
        </div>
      </Field>
      <Field label="Hook kicker (small question)">
        <Input value={project.hook.kicker} placeholder="want to travel on a budget?" onChange={(e) => setHook({ kicker: e.target.value })} />
      </Field>
      <Field label="Hook headline">
        <Textarea rows={2} value={project.hook.text} placeholder={"How I landed a *free* hotel stay in *Puerto Vallarta*"} onChange={(e) => setHook({ text: e.target.value })} />
      </Field>
      <Field label="Title style">
        <div className="grid grid-cols-4 gap-2">
          {TITLE_LOOKS.map(([v, name, sample]) => (
            <button key={v} onClick={() => setHook({ style: v })}
              className={cn("flex h-[68px] flex-col items-center justify-center gap-1 rounded-2xl border px-2 transition",
                (project.hook.style ?? "clean") === v ? "border-[var(--seafoam)] bg-[var(--seafoam)]/10" : "border-border hover:border-muted-foreground/50")}>
              {sample}
              <span className="text-[10px] text-muted-foreground">{name}</span>
            </button>
          ))}
        </div>
        {project.hook.style === "big" && (
          <div className="text-[11px] leading-relaxed text-muted-foreground">One huge word that sits behind you. Put *stars* around the word you want big. Without stars I pick the place.</div>
        )}
        {(project.hook.style ?? "clean") === "mixed" && (
          <div className="text-[11px] leading-relaxed text-muted-foreground">Put *stars* around words to pick the fancy ones. Without stars I pick the promise word and the place.</div>
        )}
      </Field>
      {(project.hook.style ?? "clean") === "clean" && (
        <Field label="Title font">
          <FontGrid sample="Bali trip" value={(st.hook_font as string) ?? "TikTok Sans Bold"}
            options={TITLE_FONTS.map(([font, name]) => ({ font, name, key: font }))}
            onPick={(f) => setStyle({ hook_font: f, hook_size: resize(st.hook_size, (st.hook_font as string) ?? "TikTok Sans Bold", f, 56, 130) })} />
        </Field>
      )}
      {project.hook.style === "mixed" && (
        <Field label="Script words">
          <Seg options={[["Pacifico", "Casual"], ["Pinyon Script", "Formal"], ["Imperial Script", "Calligraphy"]]}
            value={(st.mix_script as string) ?? "Pacifico"} onChange={(v) => setStyle({ mix_script: v })} />
        </Field>
      )}
      <div className="flex items-center justify-between gap-4 rounded-2xl border border-border p-4">
        <div className="flex gap-3">
          <Layers className="mt-0.5 size-4 shrink-0 text-[var(--seafoam)]" />
          <div>
            <div className="text-sm font-medium">Title behind me</div>
            <div className="text-xs leading-relaxed text-muted-foreground">You stand in front of the words. Your Mac finds you in each frame (nothing is uploaded), then tucks the title behind your head. Works best with Big word, and when you film with some space above your head.</div>
          </div>
        </div>
        <Switch checked={!!project.hook.behind} onCheckedChange={(v) => setHook({ behind: v })} />
      </div>
      {project.hook.behind && <BehindTools project={project} update={update} />}
      <Field label={`Hook height: ${Math.round((st.hook_y / 1920) * 100)}% down`}>
        <Slider min={40} max={600} step={10} value={[st.hook_y]} onValueChange={(v) => setStyle({ hook_y: v[0] })} />
      </Field>
      <Field label={`Hook size: ${st.hook_size}`}>
        <Slider min={56} max={130} step={2} value={[st.hook_size]} onValueChange={(v) => setStyle({ hook_size: v[0] })} />
      </Field>
      <Field label={`Hook on screen: ${project.hook.dur.toFixed(1)}s`}>
        <Slider min={2} max={7} step={0.5} value={[project.hook.dur]} onValueChange={(v) => setHook({ dur: v[0] })} />
      </Field>
      <Field label="Kicker color">
        <Swatches colors={KICKER_COLORS} value={st.kicker_color} onChange={(c) => setStyle({ kicker_color: c })} />
      </Field>
      <div className="h-px bg-border/60" />
      <div className="space-y-3.5 rounded-2xl border border-border p-4">
        <div>
          <div className="text-sm font-medium">Top label</div>
          <div className="text-xs text-muted-foreground">Small words that stay up top the whole video, like "backpacker gift guide". Viewers who land mid-video know what they're watching.</div>
        </div>
        <Input value={(st.topic as string) ?? ""} placeholder="e.g. backpacker gift guide" maxLength={40}
          onChange={(e) => setStyle({ topic: e.target.value })} className="h-8 text-sm" />
        {!!st.topic && (
          <>
            <Field label={`Size: ${(st.topic_size as number) ?? 58}`}>
              <Slider min={40} max={90} step={2} value={[(st.topic_size as number) ?? 58]} onValueChange={(v) => setStyle({ topic_size: v[0] })} />
            </Field>
            <Field label={`Height: ${Math.round((((st.topic_y as number) ?? 230) / 1920) * 100)}% down`}>
              <Slider min={120} max={700} step={10} value={[(st.topic_y as number) ?? 230]} onValueChange={(v) => setStyle({ topic_y: v[0] })} />
            </Field>
          </>
        )}
      </div>
      <CtaSection project={project} setStyle={setStyle} />
      <div className="h-px bg-border/60" />
      <Field label="Caption font">
        <FontGrid sample="obsessed" value={`${(st.caption_font as string) ?? "TikTok Sans SemiBold"}|${Number(st.caption_spacing ?? 0)}`}
          options={CAPTION_FONTS.map(([font, spacing, name]) => ({ font, name, spacing, key: `${font}|${spacing}` }))}
          onPick={(k) => {
            const [f, sp] = k.split("|")
            setStyle({ caption_font: f, caption_spacing: Number(sp), caption_size: resize(st.caption_size, (st.caption_font as string) ?? "TikTok Sans SemiBold", f, 40, 110) })
          }} />
      </Field>
      <Field label="Caption case">
        <div className="grid grid-cols-3 gap-1 rounded-lg bg-muted p-1 text-xs">
          {(["lower", "as_said", "upper"] as const).map((c) => (
            <button key={c} onClick={() => setStyle({ caption_case: c })}
              className={cn("rounded-md py-1.5", st.caption_case === c ? "bg-card text-foreground shadow" : "text-muted-foreground")}>
              {c === "lower" ? "lowercase" : c === "upper" ? "UPPER" : "As said"}
            </button>
          ))}
        </div>
      </Field>
      <Field label={`Caption size: ${st.caption_size}`}>
        <Slider min={40} max={110} step={2} value={[st.caption_size]} onValueChange={(v) => setStyle({ caption_size: v[0] })} />
      </Field>
      <Field label={`Caption height: ${Math.round((st.caption_y / 1920) * 100)}% down`}>
        <Slider min={500} max={1650} step={10} value={[st.caption_y]} onValueChange={(v) => setStyle({ caption_y: v[0] })} />
      </Field>
      <Field label="Caption color">
        <Swatches colors={CAPTION_COLORS} value={st.caption_color} onChange={(c) => setStyle({ caption_color: c })} />
      </Field>
      <div className="space-y-3.5 rounded-2xl border border-border p-4">
        <div className="flex items-center justify-between">
          <div>
            <div className="text-sm font-medium">Keyword pop</div>
            <div className="text-xs text-muted-foreground">Key words flash bigger in color. Pick them in Words.</div>
          </div>
          <Switch checked={!!st.pop} onCheckedChange={(v) => setStyle({ pop: v })} />
        </div>
        {!!st.pop && (
          <>
            <Swatches colors={POP_COLORS} value={st.pop_color} onChange={(c) => setStyle({ pop_color: c })} />
            <label className="flex items-center justify-between text-xs text-muted-foreground">
              Pop numbers and prices automatically
              <Switch checked={!!st.pop_numbers} onCheckedChange={(v) => setStyle({ pop_numbers: v })} />
            </label>
          </>
        )}
      </div>
      <div className="flex items-center justify-between rounded-2xl border border-border p-4">
        <div>
          <div className="text-sm font-medium">Chrome star accents</div>
          <div className="text-xs text-muted-foreground">The emo beach touch, on the hook and step titles</div>
        </div>
        <Switch checked={!!st.accents} onCheckedChange={(v) => setStyle({ accents: v })} />
      </div>
    </>
  )
}

/* ---------------- Words ---------------- */
function WordsTab({ project, words, update }: { project: Project; words: Word[]; update: (p: Partial<Project>) => void }) {
  const [check, setCheck] = useState<CheckWord[] | null>(null)
  const [draft, setDraft] = useState<Record<string, string>>({})
  const keptKey = project.sentences.filter((s) => s.keep).map((s) => s.id).join(",")
  useEffect(() => { api.checkWords(project.id).then(setCheck).catch(() => setCheck([])) }, [project.id, keptKey])
  const handled = new Set([...(project.checked ?? []).map((w) => w.toLowerCase()), ...project.fixes.map((f) => f[0].toLowerCase())])
  const open = (check ?? []).filter((c) => !handled.has(c.word.toLowerCase()))
  const markOk = (w: string) => update({ checked: [...(project.checked ?? []), w.toLowerCase()] })
  const fix = (w: string) => {
    const v = (draft[w] ?? "").trim()
    if (v) update({ fixes: [...project.fixes, [w.toLowerCase(), v]] })
  }

  const pops = new Set(project.emphasis ?? [])
  const togglePop = (i: number) => {
    const next = new Set(pops)
    if (next.has(i)) next.delete(i); else next.add(i)
    update({ emphasis: [...next].sort((a, b) => a - b) })
  }
  const byId = new Map(project.sentences.map((s) => [s.id, s]))
  const kept = project.order.map((id) => byId.get(id)!).filter((s) => s?.keep)

  return (
    <>
      <section className="space-y-2">
        <SectionTitle title="Check words" sub="Words the transcriber wasn't sure about. Fix them before they get burned in." />
        {check === null && <div className="text-xs text-muted-foreground">Checking…</div>}
        {check !== null && open.length === 0 && <div className="flex items-center gap-1.5 text-xs text-[var(--seafoam)]"><Check className="size-3.5" /> Nothing left to check.</div>}
        {open.map((c) => (
          <div key={c.word} className="space-y-1.5 rounded-lg border border-border/70 p-2.5">
            <div className="flex items-center gap-2 text-sm">
              <span className="font-semibold">{c.word}</span>
              <span className="text-[11px] text-muted-foreground">{c.sure}% sure · {fmt(c.time)}</span>
            </div>
            <div className="text-[11px] italic text-muted-foreground">“{c.context}”</div>
            <div className="flex gap-1.5">
              <Input className="h-8 text-xs" placeholder="correct spelling" value={draft[c.word] ?? ""}
                onChange={(e) => setDraft({ ...draft, [c.word]: e.target.value })} onKeyDown={(e) => { if (e.key === "Enter") fix(c.word) }} />
              <SmoothButton size="sm" variant="outline" disabled={!(draft[c.word] ?? "").trim()} onClick={() => fix(c.word)}>Fix</SmoothButton>
              <SmoothButton size="sm" variant="ghost" onClick={() => markOk(c.word)}>Looks right</SmoothButton>
            </div>
          </div>
        ))}
      </section>

      <section className="space-y-2">
        <SectionTitle title="Pop words" sub="Tap the words that should flash in color. Keep it to the important ones." />
        <div className="max-h-[320px] space-y-2 overflow-y-auto rounded-lg border border-border/70 p-2.5 text-sm leading-relaxed">
          {kept.map((s) => (
            <p key={s.id}>
              {Array.from({ length: s.w1 - s.w0 + 1 }, (_, k) => s.w0 + k).map((i) => {
                const w = words[i]
                if (!w) return null
                const auto = project.style.pop_numbers !== false && isNumberWord(w.w.replace(/[.,!?;:]+$/, ""))
                const on = pops.has(i) || auto
                return (
                  <button key={i} onClick={() => togglePop(i)} disabled={auto}
                    className={cn("mr-1 rounded px-0.5 transition", on ? "font-semibold" : "hover:bg-muted")}
                    style={on ? { color: project.style.pop_color } : undefined}>{w.w}</button>
                )
              })}
            </p>
          ))}
        </div>
      </section>

      <section className="space-y-2">
        <SectionTitle title="Always replace" sub="Fix a word everywhere it appears in the captions." />
        {project.fixes.map(([heard, show], i) => (
          <div key={i} className="flex items-center gap-2">
            <Input value={heard} placeholder="heard" onChange={(e) => update({ fixes: project.fixes.map((f, k) => (k === i ? [e.target.value, f[1]] : f)) })} />
            <span className="text-muted-foreground">→</span>
            <Input value={show} placeholder="show" onChange={(e) => update({ fixes: project.fixes.map((f, k) => (k === i ? [f[0], e.target.value] : f)) })} />
            <button className="text-muted-foreground hover:text-[var(--coral)]" onClick={() => update({ fixes: project.fixes.filter((_, k) => k !== i) })}><Trash2 className="size-4" /></button>
          </div>
        ))}
        <SmoothButton variant="outline" size="sm" onClick={() => update({ fixes: [...project.fixes, ["", ""]] })}><Plus /> Add a fix</SmoothButton>
      </section>
    </>
  )
}

/* ---------------- Media: graphics + music ---------------- */
const cardW = (c: Card) => c.width ?? (isCutout(c) ? CUTOUT_DEFAULTS.width : CARD_DEFAULTS.width)
const cardY = (c: Card) => c.y ?? (isCutout(c) ? CUTOUT_DEFAULTS.y : CARD_DEFAULTS.y)
function MediaTab({ project, update }: { project: Project; update: (p: Partial<Project>) => void }) {
  const cards = project.cards ?? []
  const byId = new Map(project.sentences.map((s) => [s.id, s]))
  const setCard = (id: string, patch: Partial<Card>) => update({ cards: cards.map((c) => (c.id === id ? { ...c, ...patch } : c)) })
  const [picker, setPicker] = useState<string | null>(null)
  const addFor = (sid: string) => setPicker(sid)
  const setFrame = (c: Card, v: CardFrame) => {
    // switching between the cut-out and a framed photo swaps which version of the image is shown
    const file = v === "cutout" ? (c.cut ?? c.file) : (c.original ?? c.file)
    setCard(c.id, { frame: v, file, tilt: null, ...(v === "cutout" ? {} : { anim: c.anim === "pop" ? "pop" : null }) })
  }
  const ideas = (project.card_ideas ?? []).filter((i) => !cards.some((c) => c.sid === i.sid) && byId.get(i.sid)?.keep)

  return (
    <>
      <section className="space-y-2">
        {picker && (
          <GraphicsPicker pid={project.id} line={byId.get(picker)?.text} onClose={() => setPicker(null)}
            onPick={(m) => { update({ cards: [...cards, cardFromPick(picker, m)] }); setPicker(null) }} />
        )}
        <SectionTitle title="Graphics" sub="Add one with + graphic on any kept line. Cut-outs pop in beside your head while you say it, then gently sway, like the products in your gift guide." />
        {cards.length === 0 && ideas.length === 0 && <div className="text-xs text-muted-foreground">No graphics yet.</div>}
        {cards.map((c) => (
          <div key={c.id} className="space-y-2.5 rounded-xl border border-border/70 p-2.5">
            <div className="flex gap-2.5">
              <img src={api.mediaUrl(project.id, c.file)} className={cn("h-16 w-16 shrink-0 rounded-lg", isCutout(c) ? "checker object-contain p-1" : "object-cover")} />
              <div className="min-w-0 flex-1">
                <div className="line-clamp-2 text-xs text-muted-foreground">“{byId.get(c.sid)?.text ?? "sentence was removed"}”</div>
                {!byId.get(c.sid)?.keep && <div className="text-[11px] text-[var(--coral)]">This sentence is cut, so the card won't show.</div>}
              </div>
              <button className="self-start text-muted-foreground hover:text-[var(--coral)]" onClick={() => update({ cards: cards.filter((x) => x.id !== c.id) })}><Trash2 className="size-4" /></button>
            </div>
            <Seg options={[["left", "Left"], ["center", "Middle"], ["right", "Right"]]} value={c.side ?? CARD_DEFAULTS.side}
              onChange={(v) => setCard(c.id, { side: v as CardSide, tilt: null })} />
            <Seg options={[...(c.cut || isCutout(c) ? [["cutout", "Cut-out"]] as [string, string][] : []), ["white", "White"], ["chrome", "Chrome"], ["seafoam", "Seafoam"], ["none", "None"]]}
              value={c.frame ?? CARD_DEFAULTS.frame} onChange={(v) => setFrame(c, v as CardFrame)} />
            <Seg options={[["pop", "Pop in"], ["slide", "Slide in"]]} value={cardAnim(c)} onChange={(v) => setCard(c.id, { anim: v as CardAnim })} />
            {cardAnim(c) === "pop" && <Seg options={[["float", "Sways"], ["still", "Stays still"]]} value={c.motion ?? "float"} onChange={(v) => setCard(c.id, { motion: v as "float" | "still" })} />}
            <MiniSlider label={`Size ${cardW(c)}px`} min={200} max={760} step={10} value={cardW(c)} onChange={(v) => setCard(c.id, { width: v })} />
            <MiniSlider label={`Height ${Math.round((cardY(c) / 1920) * 100)}% down`} min={280} max={1100} step={10} value={cardY(c)} onChange={(v) => setCard(c.id, { y: v })} />
            <MiniSlider label={`On screen ${(c.dur ?? CARD_DEFAULTS.dur).toFixed(1)}s`} min={1.5} max={8} step={0.1} value={c.dur ?? CARD_DEFAULTS.dur} onChange={(v) => setCard(c.id, { dur: v })} />
          </div>
        ))}
        {ideas.length > 0 && (
          <div className="space-y-1.5">
            <div className="text-[11px] uppercase tracking-wide text-muted-foreground">Claude's photo ideas</div>
            {ideas.map((i) => (
              <button key={i.sid} onClick={() => addFor(i.sid)}
                className="flex w-full items-start gap-2 rounded-lg border border-dashed border-[var(--carib)]/50 p-2 text-left text-xs hover:bg-[var(--carib)]/10">
                <ImagePlus className="mt-0.5 size-3.5 shrink-0 text-[var(--carib)]" />
                <span><b>{i.idea}</b><br /><span className="text-muted-foreground">“{byId.get(i.sid)?.text}”</span></span>
              </button>
            ))}
          </div>
        )}
      </section>
      <MusicSection project={project} update={update} />
    </>
  )
}

function MusicSection({ project, update }: { project: Project; update: (p: Partial<Project>) => void }) {
  const [tracks, setTracks] = useState<string[]>([])
  const [err, setErr] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)
  useEffect(() => { api.music().then(setTracks).catch(() => {}) }, [])
  const settings = project.settings ?? {}
  const current = settings.music ?? null
  const db = settings.music_db ?? -22
  const set = (patch: Partial<NonNullable<Project["settings"]>>) => update({ settings: { ...settings, ...patch } })
  const upload = async () => {
    const f = await pickFile("audio/*,.mp3,.m4a,.wav,.aac,.aif,.aiff")
    if (!f) return
    setBusy(true); setErr(null)
    try { const r = await api.uploadMusic(f); setTracks(r.all); set({ music: r.name }) } catch (e) { setErr((e as Error).message) }
    setBusy(false)
  }
  return (
    <section className="space-y-2">
      <SectionTitle title="Music bed" sub="Plays quietly under your voice and dips more whenever you talk." />
      <div className="space-y-1">
        <TrackRow name="No music" active={!current} onClick={() => set({ music: null })} />
        {tracks.map((t) => <TrackRow key={t} name={t} active={current === t} onClick={() => set({ music: t })} />)}
      </div>
      <SmoothButton variant="outline" size="sm" loading={busy} onClick={upload}><Upload /> Add a song</SmoothButton>
      {err && <div className="text-xs text-[var(--coral)]">{err}</div>}
      {current && (
        <>
          <audio controls src={api.musicUrl(current)} className="h-8 w-full" />
          <MiniSlider label={`Music level ${db} dB`} min={-34} max={-12} step={1} value={db} onChange={(v) => set({ music_db: v })} />
        </>
      )}
      <p className="text-[11px] text-muted-foreground">Use songs you have the rights to. For TikTok and Reels, adding a trending sound in the app after you upload is often better for reach.</p>
    </section>
  )
}

function TrackRow({ name, active, onClick }: { name: string; active: boolean; onClick: () => void }) {
  return (
    <button onClick={onClick} className={cn("flex w-full items-center gap-2 rounded-lg px-2.5 py-1.5 text-left text-xs transition",
      active ? "bg-[var(--seafoam)]/15 text-foreground" : "text-muted-foreground hover:bg-muted")}>
      <Music2 className={cn("size-3.5", active && "text-[var(--seafoam)]")} /> <span className="truncate">{name}</span>
    </button>
  )
}

/* ---------------- Export ---------------- */
function ExportTab({ project, onReload }: { project: Project; onReload: () => Promise<void> }) {
  const [job, setJob] = useState<Job | null>(null)
  const [err, setErr] = useState<string | null>(null)
  const latest = project.exports?.[project.exports.length - 1]
  const doExport = async () => {
    setErr(null)
    try {
      const j = await api.exportVideo(project.id)
      setJob(j)
      await pollJob(j.id, setJob)
      await onReload()
    } catch (e) { setErr((e as Error).message) }
    setJob(null)
  }
  return (
    <>
      <SmoothButton size="lg" className="w-full" loading={!!job} onClick={doExport}><Wand2 /> {job ? "Rendering…" : "Export 9:16 video"}</SmoothButton>
      {job && <div className="space-y-1"><Progress value={job.progress * 100} /><div className="text-xs text-muted-foreground">{job.stage} · {Math.round(job.progress * 100)}%</div></div>}
      {err && <div className="text-sm text-[var(--coral)]">{err}</div>}
      {latest && !job && (
        <div className="space-y-3">
          <VideoAmbient src={api.exportUrl(latest.path)} alt="Latest export" controls className="mx-auto w-[220px]" rounded={20} />
          <div className="text-center text-xs text-muted-foreground">{fmt(latest.duration)} · {latest.cuts} cuts · post kit and edit notes saved next to it</div>
          <SmoothButton variant="outline" size="sm" className="w-full" onClick={() => api.reveal(latest.path)}><FolderSearch /> Show in Finder</SmoothButton>
        </div>
      )}
      {!job && <PostKitBox project={project} />}
      {project.exports.length > 1 && (
        <div className="text-xs text-muted-foreground">{project.exports.length} versions saved in Movies › Cole Curates Studio › exports</div>
      )}
    </>
  )
}

function PostKitBox({ project }: { project: Project }) {
  const [kit, setKit] = useState<PostKit | null>(project.postkit ?? null)
  const [busy, setBusy] = useState(false)
  const latest = project.exports?.[project.exports.length - 1]
  const make = async () => { setBusy(true); try { setKit(await api.postkit(project.id)) } catch { /* keep the old one */ } setBusy(false) }
  return (
    <div className="space-y-4 rounded-2xl border border-border p-4">
      <SectionTitle title="Post kit" sub="Everything besides the video, so posting takes two minutes. Saved next to every export, with a cover image." />
      {latest?.cover && <img src={api.coverUrl(latest.cover)} className="mx-auto w-[120px] rounded-xl border border-border" alt="Cover" />}
      {kit ? (
        <>
          <CopyLine label="Caption" text={kit.caption} />
          <CopyLine label="Hashtags" text={kit.hashtags.join(" ")} />
          <CopyLine label="Pin this as the first comment" text={kit.comment_prompt} />
          {kit.note && <div className="text-[11px] text-muted-foreground">{kit.note}</div>}
        </>
      ) : <div className="text-xs text-muted-foreground">Not written yet.</div>}
      <SmoothButton variant="outline" size="sm" className="w-full" loading={busy} onClick={make}><Sparkles /> {kit ? "Write it again" : "Write my post kit"}</SmoothButton>
    </div>
  )
}

/* ---------------- bits ---------------- */
function Field({ label, children }: { label: string; children: React.ReactNode }) {
  return <div className="space-y-2.5"><Label className="text-[11px] font-medium uppercase tracking-wider text-muted-foreground">{label}</Label>{children}</div>
}

function SectionTitle({ title, sub }: { title: string; sub: string }) {
  return <div className="space-y-1"><div className="text-sm font-semibold">{title}</div><div className="text-xs leading-relaxed text-muted-foreground">{sub}</div></div>
}

function Chip({ active, onClick, children }: { active: boolean; onClick: () => void; children: React.ReactNode }) {
  return (
    <button onClick={onClick} className={cn("rounded-full border px-3 py-1 text-xs transition",
      active ? "border-[var(--seafoam)] bg-[var(--seafoam)]/15 text-foreground" : "border-border text-muted-foreground hover:text-foreground")}>
      {children}
    </button>
  )
}

function Seg({ options, value, onChange }: { options: [string, string][]; value: string; onChange: (v: string) => void }) {
  return (
    <div className="grid gap-1 rounded-lg bg-muted p-1 text-[11px]" style={{ gridTemplateColumns: `repeat(${options.length}, 1fr)` }}>
      {options.map(([v, l]) => (
        <button key={v} onClick={() => onChange(v)} className={cn("rounded-md py-1", value === v ? "bg-card text-foreground shadow" : "text-muted-foreground")}>{l}</button>
      ))}
    </div>
  )
}

function MiniSlider({ label, min, max, step, value, onChange }: { label: string; min: number; max: number; step: number; value: number; onChange: (v: number) => void }) {
  return (
    <div className="space-y-1.5">
      <div className="text-[11px] text-muted-foreground">{label}</div>
      <Slider min={min} max={max} step={step} value={[value]} onValueChange={(v) => onChange(v[0])} />
    </div>
  )
}

function Swatches({ colors, value, onChange }: { colors: string[]; value: string; onChange: (c: string) => void }) {
  return (
    <div className="flex gap-2">
      {colors.map((c) => (
        <button key={c} onClick={() => onChange(c)} style={{ background: c }}
          className={cn("size-8 rounded-full border-2 transition", value?.toUpperCase() === c ? "border-white scale-110" : "border-transparent")} />
      ))}
    </div>
  )
}
