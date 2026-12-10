import { useState } from "react"
import { ChevronDown, FlaskConical, Star } from "lucide-react"
import { Input } from "@/components/ui/input"
import { api, GOALS, pollJob, type HookIdea, type Project } from "@/lib/api"
import { SiriOrb, SmoothButton, ORB_COLORS } from "./shims"
import { cn } from "@/lib/utils"

interface Props {
  project: Project
  update: (p: Partial<Project>) => void
  onReload: () => Promise<void>
  onPinOpening: (sid: string) => void
}

/** Rewrite the hook 10 times, each one better for the one viewer you pick. */
export default function HookLab({ project, update, onReload, onPinOpening }: Props) {
  const lab = project.hook_lab
  const [open, setOpen] = useState(false)
  const [viewer, setViewer] = useState(lab?.viewer ?? "")
  const [goal, setGoal] = useState(lab?.goal ?? "views")
  const [running, setRunning] = useState(false)
  const [err, setErr] = useState<string | null>(null)
  const byId = new Map(project.sentences.map((s) => [s.id, s]))

  const run = async () => {
    setRunning(true); setErr(null)
    try {
      const job = await api.hooks(project.id, viewer, goal, 10)
      await pollJob(job.id, () => {})
      await onReload()
    } catch (e) { setErr((e as Error).message) }
    setRunning(false)
  }

  const use = (h: HookIdea) => {
    update({ hook: { ...project.hook, text: h.headline, kicker: h.kicker } })
    if (h.opening_sentence_id && !byId.get(h.opening_sentence_id)?.hook) onPinOpening(h.opening_sentence_id)
  }

  return (
    <div className="rounded-xl border border-border bg-card/70">
      <button className="flex w-full items-center gap-2 p-3 text-left" onClick={() => setOpen(!open)}>
        <FlaskConical className="size-4 text-[var(--coral)]" />
        <span className="text-sm font-medium">Hook lab</span>
        <span className="text-xs text-muted-foreground">10 rewrites for one viewer</span>
        <ChevronDown className={cn("ml-auto size-4 text-muted-foreground transition", open && "rotate-180")} />
      </button>
      {open && (
        <div className="space-y-3 px-3 pb-3">
          <Input value={viewer} onChange={(e) => setViewer(e.target.value)}
            placeholder="Who is this for? e.g. 24, wants to travel, thinks it's too expensive" />
          <div className="flex flex-wrap gap-1.5">
            {GOALS.map((g) => (
              <button key={g.id} onClick={() => setGoal(g.id)}
                className={cn("rounded-full border px-2.5 py-1 text-xs transition",
                  goal === g.id ? "border-[var(--coral)] bg-[var(--coral)]/15 text-foreground" : "border-border text-muted-foreground hover:text-foreground")}>
                {g.label}
              </button>
            ))}
          </div>
          <div className="flex items-center gap-3">
            {running && <SiriOrb size="36px" state="thinking" colors={ORB_COLORS} />}
            <SmoothButton size="sm" loading={running} onClick={run}>{running ? "Writing 10 hooks…" : lab ? "Write 10 more" : "Write 10 hooks"}</SmoothButton>
          </div>
          {err && <div className="text-xs text-[var(--coral)]">{err}</div>}
          {lab && !running && (
            <ol className="max-h-[340px] space-y-1.5 overflow-y-auto pr-1">
              {lab.ideas.map((h, i) => (
                <li key={i} className={cn("rounded-lg border p-2.5", i === lab.best ? "border-[var(--seafoam)]/70 bg-[var(--seafoam)]/10" : "border-border/60")}>
                  <div className="flex items-start gap-2">
                    <span className="mt-0.5 w-5 shrink-0 font-mono text-[11px] text-muted-foreground">{i + 1}</span>
                    <div className="min-w-0 flex-1">
                      <div className="text-xs italic text-[var(--seafoam)]">{h.kicker}</div>
                      <div className="font-['Bebas_Neue'] text-xl leading-tight tracking-wide">{h.headline}</div>
                      <div className="mt-0.5 text-[11px] text-muted-foreground">{h.what_changed}</div>
                      {h.opening_sentence_id && byId.get(h.opening_sentence_id) && (
                        <div className="mt-1 truncate text-[11px] text-muted-foreground">opens with: “{byId.get(h.opening_sentence_id)!.text}”</div>
                      )}
                    </div>
                    <div className="flex shrink-0 flex-col items-end gap-1">
                      {i === lab.best && <Star className="size-3.5 fill-[var(--seafoam)] text-[var(--seafoam)]" />}
                      <SmoothButton size="xs" variant="outline" onClick={() => use(h)}>Use</SmoothButton>
                    </div>
                  </div>
                </li>
              ))}
            </ol>
          )}
        </div>
      )}
    </div>
  )
}
