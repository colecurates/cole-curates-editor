import { useEffect, useState } from "react"
import { Clapperboard, Copy, Check, Star } from "lucide-react"
import { Input } from "@/components/ui/input"
import { Slider } from "@/components/ui/slider"
import { Textarea } from "@/components/ui/textarea"
import { api, GOALS, pollJob, type ScriptRun } from "@/lib/api"
import { SiriOrb, SmoothButton, ORB_COLORS } from "@/components/studio/shims"
import { cn } from "@/lib/utils"

/** Before you film: rewrite the script again and again for one viewer and one goal. */
export default function ScriptCoach() {
  const [script, setScript] = useState("")
  const [viewer, setViewer] = useState("")
  const [goal, setGoal] = useState("shares")
  const [rounds, setRounds] = useState(10)
  const [running, setRunning] = useState(false)
  const [err, setErr] = useState<string | null>(null)
  const [runs, setRuns] = useState<ScriptRun[]>([])
  const [active, setActive] = useState<ScriptRun | null>(null)

  useEffect(() => {
    const pre = localStorage.getItem("cc_script_prefill")
    if (pre) { setScript(pre); localStorage.removeItem("cc_script_prefill") }
  }, [])
  useEffect(() => { api.scripts().then((r) => { setRuns(r); setActive(r[0] ?? null) }).catch(() => {}) }, [])

  const run = async () => {
    setRunning(true); setErr(null)
    try {
      const job = await api.scriptCoach(script, viewer, goal, rounds)
      const done = await pollJob(job.id, () => {})
      const rec = done.result as unknown as ScriptRun
      setRuns((r) => [rec, ...r]); setActive(rec)
    } catch (e) { setErr((e as Error).message) }
    setRunning(false)
  }

  const reopen = (r: ScriptRun) => { setActive(r); setScript(r.script); setViewer(r.viewer); setGoal(r.goal) }

  return (
    <div className="grid h-full min-h-0 grid-cols-[420px_1fr]">
      <section className="flex min-h-0 flex-col gap-4 overflow-y-auto border-r border-border/60 p-5">
        <div>
          <div className="font-['Bebas_Neue'] text-3xl tracking-wide">Script coach</div>
          <p className="text-sm text-muted-foreground">
            The script decides if people stay, more than the edit does. Paste a rough script or just the idea,
            pick who it's for and what you want them to do, and get {rounds} rewrites, each one sharper than the last.
          </p>
        </div>
        <Textarea rows={9} value={script} onChange={(e) => setScript(e.target.value)}
          placeholder={"e.g. how I got free housing in Puerto Vallarta by volunteering at a hotel through Worldpackers, what the host asked for, and what I'd do differently"} />
        <Input value={viewer} onChange={(e) => setViewer(e.target.value)} placeholder="Who is it for? e.g. 22-28, wants to travel long term, thinks it costs too much" />
        <div className="space-y-2">
          <div className="text-xs uppercase tracking-wide text-muted-foreground">What should they do after watching?</div>
          <div className="flex flex-wrap gap-1.5">
            {GOALS.map((g) => (
              <button key={g.id} onClick={() => setGoal(g.id)}
                className={cn("rounded-full border px-3 py-1 text-xs transition",
                  goal === g.id ? "border-[var(--coral)] bg-[var(--coral)]/15 text-foreground" : "border-border text-muted-foreground hover:text-foreground")}>
                {g.label}
              </button>
            ))}
          </div>
        </div>
        <div className="space-y-2">
          <div className="text-xs uppercase tracking-wide text-muted-foreground">Rewrites: {rounds}</div>
          <Slider min={3} max={12} step={1} value={[rounds]} onValueChange={(v) => setRounds(v[0])} />
        </div>
        <div className="flex items-center gap-3">
          {running && <SiriOrb size="44px" state="thinking" colors={ORB_COLORS} />}
          <SmoothButton loading={running} disabled={script.trim().length < 10} onClick={run}>
            <Clapperboard /> {running ? `Rewriting ${rounds} times…` : "Coach my script"}
          </SmoothButton>
        </div>
        {err && <div className="text-sm text-[var(--coral)]">{err}</div>}
        <p className="text-[11px] text-muted-foreground">Uses your Brand notes (about you, your strategy, your style) so it sounds like you. Only text is sent to Claude.</p>
        {runs.length > 0 && (
          <div className="space-y-1.5">
            <div className="text-xs uppercase tracking-wide text-muted-foreground">Past sessions</div>
            {runs.map((r) => (
              <button key={r.id} onClick={() => reopen(r)}
                className={cn("block w-full truncate rounded-lg px-2.5 py-1.5 text-left text-xs", active?.id === r.id ? "bg-muted text-foreground" : "text-muted-foreground hover:bg-muted/60")}>
                {new Date(r.time * 1000).toLocaleDateString()} · {r.goal} · {r.script.slice(0, 60)}
              </button>
            ))}
          </div>
        )}
      </section>

      <section className="min-h-0 overflow-y-auto p-6">
        {!active && !running && (
          <div className="grid h-full place-items-center text-center text-sm text-muted-foreground">
            Your rewrites show up here. The best one is pinned on top with what to put on screen and how to film it.
          </div>
        )}
        {running && <div className="grid h-full place-items-center"><SiriOrb size="140px" state="thinking" colors={ORB_COLORS} /></div>}
        {active && !running && <Results run={active} />}
      </section>
    </div>
  )
}

function Results({ run }: { run: ScriptRun }) {
  const best = run.versions[run.best]
  return (
    <div className="mx-auto max-w-3xl space-y-5">
      {best && (
        <div className="rounded-2xl border border-[var(--seafoam)]/60 bg-[var(--seafoam)]/[0.07] p-5 shadow-[0_0_60px_-30px_var(--seafoam)]">
          <div className="flex items-center gap-2 text-xs uppercase tracking-widest text-[var(--seafoam)]"><Star className="size-3.5 fill-current" /> Best version · #{run.best + 1}</div>
          <div className="mt-3 font-['Bebas_Neue'] text-4xl leading-none tracking-wide">{run.on_screen_hook}</div>
          <div className="mt-1 text-xs text-muted-foreground">on-screen hook</div>
          <p className="mt-4 text-lg font-medium">{best.hook_line}</p>
          <p className="mt-2 whitespace-pre-line leading-relaxed text-foreground/90">{best.script}</p>
          <div className="mt-4 flex items-center gap-2"><CopyBtn text={`${best.hook_line}\n\n${best.script}`} /></div>
          {run.filming_tips?.length > 0 && (
            <ul className="mt-4 space-y-1 border-t border-border/60 pt-3 text-sm text-muted-foreground">
              {run.filming_tips.map((t, i) => <li key={i}>🎬 {t}</li>)}
            </ul>
          )}
        </div>
      )}
      <div className="text-xs uppercase tracking-widest text-muted-foreground">Every rewrite, in order</div>
      <ol className="space-y-3">
        {run.versions.map((v, i) => (
          <li key={i} className={cn("rounded-xl border p-4", i === run.best ? "border-[var(--seafoam)]/40" : "border-border/70")}>
            <div className="flex items-start gap-3">
              <span className="font-mono text-xs text-muted-foreground">{i + 1}</span>
              <div className="min-w-0 flex-1">
                <p className="font-medium">{v.hook_line}</p>
                <p className="mt-1 whitespace-pre-line text-sm leading-relaxed text-foreground/80">{v.script}</p>
                <p className="mt-2 text-xs text-[var(--carib)]">↳ {v.what_changed}</p>
              </div>
              <CopyBtn text={`${v.hook_line}\n\n${v.script}`} small />
            </div>
          </li>
        ))}
      </ol>
    </div>
  )
}

function CopyBtn({ text, small }: { text: string; small?: boolean }) {
  const [ok, setOk] = useState(false)
  return (
    <SmoothButton size={small ? "xs" : "sm"} variant="outline"
      onClick={async () => { await navigator.clipboard.writeText(text); setOk(true); setTimeout(() => setOk(false), 1500) }}>
      {ok ? <Check /> : <Copy />} {small ? "" : ok ? "Copied" : "Copy script"}
    </SmoothButton>
  )
}
