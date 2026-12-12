import { useState } from "react"
import { ArrowDown, ArrowUp, Camera, ImageIcon, Pin, Plus, Sparkles, Tag, Eye, EyeOff } from "lucide-react"
import { Badge } from "@/components/ui/badge"
import { Slider } from "@/components/ui/slider"
import { Tooltip, TooltipContent, TooltipTrigger } from "@/components/ui/tooltip"
import { api, fmt, pollJob, type Project, type Sentence, type Word } from "@/lib/api"
import ReviseBox from "./ReviseBox"
import GraphicsPicker, { cardFromPick } from "./GraphicsPicker"
import HookLab from "./HookLab"
import { SiriOrb, SmoothButton, ORB_COLORS } from "./shims"
import { cn } from "@/lib/utils"

const FLAG_TEXT: Record<string, string> = { retake: "retake", filler: "filler", false_start: "false start", unfinished: "unfinished" }

interface Props {
  project: Project
  words: Word[]
  update: (p: Partial<Project>) => void
  kept: { secs: number; count: number }
  onReload: () => Promise<void>
  saving: boolean
}

export default function StoryList({ project, update, kept, onReload, saving }: Props) {
  const [target, setTarget] = useState(75)
  const [ai, setAi] = useState<{ running: boolean; error?: string }>({ running: false })
  const [showCut, setShowCut] = useState(true)
  const byId = new Map(project.sentences.map((s) => [s.id, s]))
  const ordered = project.order.map((id) => byId.get(id)!).filter(Boolean)

  const patchSentence = (id: string, patch: Partial<Sentence>) =>
    update({ sentences: project.sentences.map((s) => (s.id === id ? { ...s, ...patch } : s)) })

  const move = (id: string, dir: -1 | 1) => {
    const o = [...project.order]; const i = o.indexOf(id); const j = i + dir
    if (j < 0 || j >= o.length) return
    ;[o[i], o[j]] = [o[j], o[i]]
    update({ order: o })
  }

  const pinHook = (id: string) => {
    const s = byId.get(id)!
    const isHook = !s.hook
    const o = project.order.filter((x) => x !== id)
    const firstNonHook = o.findIndex((x) => !byId.get(x)?.hook)
    if (isHook) o.splice(firstNonHook === -1 ? o.length : firstNonHook, 0, id)
    else {
      // un-pin: return it to its original position among non-hook sentences
      const orig = project.sentences.map((x) => x.id)
      let k = o.findIndex((x) => !byId.get(x)?.hook && orig.indexOf(x) > orig.indexOf(id))
      if (k === -1) k = o.length
      o.splice(k, 0, id)
    }
    update({ order: o, sentences: project.sentences.map((x) => (x.id === id ? { ...x, hook: isHook, keep: isHook ? true : x.keep } : x)) })
  }

  const [picker, setPicker] = useState<string | null>(null)
  const addCard = (sid: string) => setPicker(sid)
  const cardsBySid = new Map<string, number>()
  for (const c of project.cards ?? []) cardsBySid.set(c.sid, (cardsBySid.get(c.sid) ?? 0) + 1)
  const ideaBySid = new Map((project.card_ideas ?? []).map((c) => [c.sid, c.idea]))

  const runAi = async () => {
    setAi({ running: true })
    try {
      const job = await api.aiCut(project.id, target)
      await pollJob(job.id, () => {})
      await onReload()
      setAi({ running: false })
    } catch (e) { setAi({ running: false, error: (e as Error).message }) }
  }

  return (
    <section className="flex min-h-0 flex-col border-r border-border/60">
      {picker && (
        <GraphicsPicker pid={project.id} line={byId.get(picker)?.text} onClose={() => setPicker(null)}
          onPick={(m) => { update({ cards: [...(project.cards ?? []), cardFromPick(picker, m)] }); setPicker(null) }} />
      )}
      <div className="max-h-[56%] space-y-4 overflow-y-auto border-b border-border/60 px-5 py-5">
        <div className="flex items-center gap-3">
          <div>
            <div className="font-extrabold text-xl tracking-tight">Story</div>
            <div className="mt-0.5 text-xs text-muted-foreground">
              {kept.count} sentences · about {fmt(kept.secs)} of {fmt(project.duration)} {saving && "· saving…"}
            </div>
            <div className="mt-1 text-[11px] text-muted-foreground/80">Tap a line to keep or cut it. Tap <span className="text-[var(--carib)]">+ graphic</span> to pop a product in beside you while you say it.</div>
          </div>
          <div className="flex-1" />
          <Tooltip><TooltipTrigger asChild>
            <button className="text-muted-foreground hover:text-foreground" onClick={() => setShowCut(!showCut)}>
              {showCut ? <Eye className="size-4" /> : <EyeOff className="size-4" />}
            </button>
          </TooltipTrigger><TooltipContent>{showCut ? "Hide cut sentences" : "Show cut sentences"}</TooltipContent></Tooltip>
        </div>
        <div className="flex items-center gap-3 rounded-2xl border border-border bg-card/70 px-4 py-3.5">
          {ai.running ? <SiriOrb size="44px" state="thinking" colors={ORB_COLORS} /> : <Sparkles className="size-5 text-[var(--seafoam)]" />}
          <div className="flex-1">
            <div className="text-sm font-medium">AI story cut</div>
            <div className="flex items-center gap-2 text-xs text-muted-foreground">
              target {target}s
              <Slider className="w-32" min={30} max={180} step={5} value={[target]} onValueChange={(v) => setTarget(v[0])} />
            </div>
          </div>
          <SmoothButton size="sm" loading={ai.running} onClick={runAi}>{ai.running ? "Reading…" : "Cut my story"}</SmoothButton>
        </div>
        {ai.error && <div className="text-xs text-[var(--coral)]">{ai.error}</div>}
        {project.ai_notes && !ai.running && <div className="rounded-lg bg-muted/60 p-2 text-xs text-muted-foreground">✦ {project.ai_notes}</div>}
        <ReviseBox project={project} onReload={onReload} />
        <HookLab project={project} update={update} onReload={onReload}
          onPinOpening={(sid) => { if (!byId.get(sid)?.hook) pinHook(sid) }} />
      </div>

      <div className="min-h-0 flex-1 overflow-y-auto px-3 py-3">
        {ordered.map((s, i) => {
          if (!showCut && !s.keep) return null
          return (
            <div key={s.id} className={cn(
              "group mb-2 flex items-start gap-3 rounded-2xl border border-transparent px-4 py-3 transition",
              s.keep ? "bg-card/70 hover:border-border" : "opacity-45 hover:opacity-80",
              s.hook && "border-[var(--coral)]/60 bg-[var(--coral)]/10",
            )}>
              <button className="mt-0.5 w-11 shrink-0 text-left font-mono text-[11px] text-muted-foreground" onClick={() => patchSentence(s.id, { keep: !s.keep })}>
                {fmt(s.start)}
              </button>
              <div className="min-w-0 flex-1 cursor-pointer" onClick={() => patchSentence(s.id, { keep: !s.keep })}>
                <div className="flex flex-wrap items-center gap-1.5">
                  {s.hook && <Badge className="bg-[var(--coral)] text-[10px] text-black">HOOK</Badge>}
                  {s.flag && <Badge variant="outline" className="text-[10px]">{FLAG_TEXT[s.flag]}</Badge>}
                  {s.label && <Badge variant="secondary" className="text-[10px] text-[var(--seafoam)]">{s.label}</Badge>}
                  {cardsBySid.has(s.id) && <Badge variant="outline" className="gap-1 border-[var(--carib)]/60 text-[10px] text-[var(--carib)]"><ImageIcon className="size-3" />graphic</Badge>}
                </div>
                <p className={cn("mt-0.5 text-sm leading-relaxed", !s.keep && "line-through")}>{s.text}</p>
                {s.keep && ideaBySid.has(s.id) && !cardsBySid.has(s.id) && (
                  <button className="mt-1 flex items-center gap-1 text-left text-[11px] text-[var(--carib)] hover:underline"
                    onClick={(e) => { e.stopPropagation(); addCard(s.id) }}>
                    <Camera className="size-3 shrink-0" /> photo idea: {ideaBySid.get(s.id)}
                  </button>
                )}
              </div>
              {s.keep && (
                <button onClick={() => addCard(s.id)} title="Pop a graphic in beside you while you say this"
                  className="mt-0.5 flex shrink-0 items-center gap-1 rounded-full border border-[var(--carib)]/50 px-2 py-0.5 text-[11px] text-[var(--carib)] transition hover:bg-[var(--carib)]/15">
                  <Plus className="size-3" /> {cardsBySid.has(s.id) ? "another" : "graphic"}
                </button>
              )}
              <div className="flex shrink-0 items-start gap-0.5 opacity-0 transition group-hover:opacity-100">
                <IconBtn tip={s.hook ? "Unpin hook" : "Pin as hook (plays first)"} onClick={() => pinHook(s.id)}><Pin className={cn("size-3.5", s.hook && "text-[var(--coral)]")} /></IconBtn>
                <IconBtn tip="Step label" onClick={() => {
                  const v = window.prompt("Step label (leave empty to remove)", s.label ?? `step ${i + 1} · `)
                  if (v !== null) patchSentence(s.id, { label: v.trim() || null })
                }}><Tag className="size-3.5" /></IconBtn>
                <IconBtn tip="Move up" onClick={() => move(s.id, -1)}><ArrowUp className="size-3.5" /></IconBtn>
                <IconBtn tip="Move down" onClick={() => move(s.id, 1)}><ArrowDown className="size-3.5" /></IconBtn>
              </div>
            </div>
          )
        })}
      </div>
    </section>
  )
}

function IconBtn({ tip, onClick, children }: { tip: string; onClick: () => void; children: React.ReactNode }) {
  return (
    <Tooltip><TooltipTrigger asChild>
      <button onClick={onClick} className="rounded-md p-1 text-muted-foreground hover:bg-muted hover:text-foreground">{children}</button>
    </TooltipTrigger><TooltipContent side="left">{tip}</TooltipContent></Tooltip>
  )
}
