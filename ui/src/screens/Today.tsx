import { useEffect, useMemo, useState } from "react"
import { Check, Sparkles, Plus, Trash2, ArrowRight, Send, BarChart3, Clapperboard, Lightbulb, Users, Handshake, CalendarClock, X } from "lucide-react"
import { Input } from "@/components/ui/input"
import { Button } from "@/components/ui/button"
import { pollJob } from "@/lib/api"
import { social, STAGES, PLAT_LABEL, k, when, type Today as TodayT, type Idea, type Task, type Stage, type Stats, type Profile } from "@/lib/social"
import { SiriOrb, SmoothButton, ORB_COLORS } from "@/components/studio/shims"
import { cn } from "@/lib/utils"

const ICON = { post: Send, stats: BarChart3, queue: Send, film: Clapperboard, ideas: Lightbulb, followers: Users, pitch: Handshake }
const STAGE_LABEL: Record<Stage, string> = { idea: "Ideas", filming: "To film", editing: "Editing", posted: "Posted" }

function greeting() {
  const h = new Date().getHours()
  return h < 12 ? "Good morning" : h < 18 ? "Good afternoon" : "Good evening"
}

export default function Today({ go }: { go: (hash: string) => void }) {
  const [t, setT] = useState<TodayT | null>(null)
  const [ideas, setIdeas] = useState<Idea[]>([])
  const [profile, setProfile] = useState<Profile | null>(null)
  const [err, setErr] = useState<string | null>(null)
  const [busy, setBusy] = useState<string | null>(null)
  const [statsFor, setStatsFor] = useState<Task | null>(null)
  const [adding, setAdding] = useState(false)

  const load = () => Promise.all([social.today().then(setT), social.ideas().then(setIdeas), social.profile().then(setProfile)])
    .catch((e) => setErr((e as Error).message))
  useEffect(() => { load() }, [])

  const toggle = async (task: Task) => {
    setT((x) => x && { ...x, tasks: x.tasks.map((y) => y.id === task.id ? { ...y, done: !y.done } : y) })
    await social.done(task.id, !task.done)
  }

  const getIdeas = async () => {
    setBusy("ideas"); setErr(null)
    try { const job = await social.generateIdeas(7); await pollJob(job.id, () => {}); await load() }
    catch (e) { setErr((e as Error).message) }
    setBusy(null)
  }

  const queue = async (task: Task) => {
    setBusy(task.id); setErr(null)
    try {
      const r = await social.newPost({ project_id: String(task.ref), video: task.video })
      const post = r.post ?? ((await pollJob(r.id!, () => {})).result as unknown as { id: string })
      go(`#/post/${post.id}`)
    } catch (e) { setErr((e as Error).message); setBusy(null) }
  }

  const act = (task: Task) => {
    if (task.kind === "post") return go(`#/post/${task.ref}`)
    if (task.kind === "stats") return setStatsFor(task)
    if (task.kind === "queue") return queue(task)
    if (task.kind === "ideas") return getIdeas()
    if (task.kind === "followers" || task.kind === "pitch") return go(task.kind === "pitch" ? "#/growth/deals" : "#/growth")
    if (task.kind === "film") {
      const idea = ideas.find((i) => i.id === task.ref)
      if (idea && idea.stage === "idea") return moveIdea(idea, "filming")
      return go("#/projects")
    }
  }

  const moveIdea = async (idea: Idea, stage: Stage) => {
    setIdeas((l) => l.map((i) => i.id === idea.id ? { ...i, stage } : i))
    await social.updateIdea(idea.id, { stage })
    social.today().then(setT)
  }

  const open = t?.tasks.filter((x) => !x.done) ?? []
  const done = t?.tasks.filter((x) => x.done) ?? []
  const weekPct = t ? Math.min(1, t.week.posted / Math.max(1, t.week.goal)) : 0

  return (
    <div className="h-full min-h-0 overflow-y-auto">
      <div className="mx-auto max-w-[1280px] space-y-6 p-6">
        <div className="flex flex-wrap items-end justify-between gap-4">
          <div>
            <div className="text-3xl font-extrabold tracking-tight">{greeting()}, Cole</div>
            <div className="text-sm text-muted-foreground">
              {new Date().toLocaleDateString([], { weekday: "long", month: "long", day: "numeric" })}
              {t ? ` · ${open.length} thing${open.length === 1 ? "" : "s"} to do today` : ""}
            </div>
          </div>
          <div className="flex gap-3">
            <Stat label="this week" value={t ? `${t.week.posted}/${t.week.goal}` : "–"} sub="posts" ring={weekPct} />
            <Stat label="followers" value={t ? k(t.followers) : "–"} sub="all platforms" />
            <Stat label="typical views" value={t?.totals && "median_views" in t.totals ? k(t.totals.median_views) : "–"} sub="per video" />
          </div>
        </div>
        {err && <div className="rounded-xl border border-[var(--coral)]/40 bg-[var(--coral)]/10 px-4 py-2 text-sm text-[var(--coral)]">{err}</div>}

        <div className="grid gap-6 lg:grid-cols-[1.35fr_1fr]">
          <section className="rounded-2xl border border-border/70 bg-card/60 p-5">
            <div className="mb-3 flex items-center justify-between">
              <div className="text-xs font-semibold uppercase tracking-[0.18em] text-muted-foreground">Today's list</div>
              {done.length > 0 && <div className="text-xs text-muted-foreground">{done.length} done</div>}
            </div>
            {!t && <div className="grid h-40 place-items-center"><SiriOrb size="60px" state="thinking" colors={ORB_COLORS} /></div>}
            {t && open.length === 0 && (
              <div className="rounded-xl bg-[var(--seafoam)]/10 p-5 text-sm">
                All clear. Film something from your idea bank below while you're in the mood, or go live your day.
              </div>
            )}
            <ul className="space-y-2">
              {[...open, ...done].map((task) => {
                const I = ICON[task.kind]
                return (
                  <li key={task.id} className={cn("group flex items-start gap-3 rounded-xl border px-3 py-3 transition",
                    task.done ? "border-transparent opacity-50" : task.urgent ? "border-[var(--coral)]/50 bg-[var(--coral)]/5" : "border-border/60 hover:border-border")}>
                    <button onClick={() => toggle(task)} aria-label="Done"
                      className={cn("mt-0.5 grid size-5 shrink-0 place-items-center rounded-full border transition",
                        task.done ? "border-[var(--seafoam)] bg-[var(--seafoam)] text-black" : "border-muted-foreground/50 hover:border-[var(--seafoam)]")}>
                      {task.done && <Check className="size-3" />}
                    </button>
                    <I className="mt-0.5 size-4 shrink-0 text-[var(--seafoam)]" />
                    <div className="min-w-0 flex-1">
                      <div className={cn("text-sm font-medium", task.done && "line-through")}>{task.title}</div>
                      <div className="text-xs text-muted-foreground">{task.detail}</div>
                    </div>
                    {!task.done && (
                      <Button size="sm" variant="ghost" disabled={busy === task.id || (task.kind === "ideas" && busy === "ideas")} onClick={() => act(task)}
                        className="shrink-0 text-[var(--seafoam)]">
                        {busy === task.id || (task.kind === "ideas" && busy === "ideas") ? "Working…" : ACTION[task.kind]} <ArrowRight className="size-3.5" />
                      </Button>
                    )}
                  </li>
                )
              })}
            </ul>
          </section>

          <div className="space-y-6">
            {t?.tip && (
              <section className="rounded-2xl border border-[var(--seafoam)]/30 bg-gradient-to-br from-[var(--seafoam)]/10 to-[var(--carib)]/5 p-5">
                <div className="mb-1.5 flex items-center gap-1.5 text-xs font-semibold uppercase tracking-[0.18em] text-[var(--seafoam)]">
                  <Sparkles className="size-3.5" /> How to grow today
                </div>
                <p className="text-sm leading-relaxed">{t.tip.text}</p>
                <button className="mt-2 text-xs text-muted-foreground hover:text-foreground" onClick={() => go("#/growth")}>See all your numbers →</button>
              </section>
            )}
            {t?.last_coach && (
              <section className="rounded-2xl border border-border/70 bg-card/60 p-5">
                <div className="mb-1 text-xs font-semibold uppercase tracking-[0.18em] text-muted-foreground">This week's plan</div>
                <div className="text-sm font-medium">{t.last_coach.headline}</div>
                <ol className="mt-2 list-decimal space-y-1 pl-4 text-sm text-muted-foreground">
                  {t.last_coach.actions.map((a, i) => <li key={i}>{a}</li>)}
                </ol>
              </section>
            )}
            <section className="rounded-2xl border border-border/70 bg-card/60 p-5">
              <div className="mb-2 flex items-center gap-1.5 text-xs font-semibold uppercase tracking-[0.18em] text-muted-foreground">
                <CalendarClock className="size-3.5" /> Coming up
              </div>
              {t && t.upcoming.length === 0 && <div className="text-sm text-muted-foreground">Nothing scheduled. Queue an edited video from the Post page.</div>}
              <ul className="space-y-1.5">
                {t?.upcoming.map((u) => (
                  <li key={u.id}>
                    <button onClick={() => go(`#/post/${u.id}`)} className="flex w-full items-center gap-2 rounded-lg px-2 py-1.5 text-left text-sm hover:bg-muted/60">
                      <span className="w-32 shrink-0 text-xs text-muted-foreground">{when(u.when)}</span>
                      <span className="min-w-0 flex-1 truncate">{u.title}</span>
                      <span className="shrink-0 text-[11px] text-muted-foreground">{u.platforms.length} platforms</span>
                    </button>
                  </li>
                ))}
              </ul>
            </section>
          </div>
        </div>

        <section className="rounded-2xl border border-border/70 bg-card/60 p-5">
          <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
            <div>
              <div className="text-lg font-bold">Idea bank</div>
              <div className="text-xs text-muted-foreground">Get the idea, film it, Studio edits it, post it everywhere. Tap the arrow on a card to move it to the next step.</div>
            </div>
            <div className="flex items-center gap-2">
              {busy === "ideas" && <SiriOrb size="32px" state="thinking" colors={ORB_COLORS} />}
              <Button variant="ghost" size="sm" onClick={() => setAdding(true)}><Plus /> Add my own</Button>
              <SmoothButton loading={busy === "ideas"} onClick={getIdeas}><Sparkles /> {busy === "ideas" ? "Thinking…" : "Get ideas"}</SmoothButton>
            </div>
          </div>
          {adding && <AddIdea pillars={profile?.pillars ?? []} onClose={() => setAdding(false)} onAdd={async (i) => { await social.addIdea(i); setAdding(false); load() }} />}
          <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-4">
            {STAGES.map((stage) => {
              const items = ideas.filter((i) => i.stage === stage)
              return (
                <div key={stage} className="min-w-0 rounded-xl bg-muted/30 p-3">
                  <div className="mb-2 flex items-center justify-between text-xs font-semibold uppercase tracking-wider text-muted-foreground">
                    {STAGE_LABEL[stage]} <span className="tabular-nums">{items.length}</span>
                  </div>
                  <div className="space-y-2">
                    {items.slice(0, stage === "posted" ? 6 : 30).map((i) => (
                      <IdeaCard key={i.id} idea={i} onMove={(s) => moveIdea(i, s)} go={go}
                        onDelete={async () => { setIdeas((l) => l.filter((x) => x.id !== i.id)); await social.deleteIdea(i.id) }} />
                    ))}
                    {items.length === 0 && <div className="py-3 text-center text-[11px] text-muted-foreground/70">empty</div>}
                  </div>
                </div>
              )
            })}
          </div>
        </section>
      </div>
      {statsFor && <StatsDialog task={statsFor} onClose={() => setStatsFor(null)} onSaved={() => { setStatsFor(null); load() }} />}
    </div>
  )
}

const ACTION: Record<Task["kind"], string> = {
  post: "Post it", stats: "Log", queue: "Queue", film: "Go", ideas: "Get ideas", followers: "Update", pitch: "Open",
}

function Stat({ label, value, sub, ring }: { label: string; value: string; sub: string; ring?: number }) {
  return (
    <div className="flex items-center gap-3 rounded-2xl border border-border/70 bg-card/60 px-4 py-2.5">
      {ring !== undefined && (
        <svg viewBox="0 0 36 36" className="size-9 -rotate-90">
          <circle cx="18" cy="18" r="15" fill="none" stroke="currentColor" strokeOpacity=".12" strokeWidth="4" />
          <circle cx="18" cy="18" r="15" fill="none" stroke="var(--seafoam)" strokeWidth="4" strokeLinecap="round"
            strokeDasharray={`${ring * 94.2} 94.2`} />
        </svg>
      )}
      <div>
        <div className="text-[10px] uppercase tracking-wider text-muted-foreground">{label}</div>
        <div className="text-xl font-extrabold leading-tight tabular-nums">{value}</div>
        <div className="text-[10px] text-muted-foreground">{sub}</div>
      </div>
    </div>
  )
}

function IdeaCard({ idea, onMove, onDelete, go }: { idea: Idea; onMove: (s: Stage) => void; onDelete: () => void; go: (h: string) => void }) {
  const n = STAGES.indexOf(idea.stage)
  const next = STAGES[n + 1]
  return (
    <div className="group rounded-lg border border-border/60 bg-card p-2.5">
      <div className="flex items-start gap-2">
        <div className="min-w-0 flex-1 text-sm font-medium leading-snug">{idea.title}</div>
        <button onClick={onDelete} className="opacity-0 transition group-hover:opacity-60 hover:!opacity-100" aria-label="Delete idea"><Trash2 className="size-3.5" /></button>
      </div>
      {idea.hook && <div className="mt-1 text-xs italic text-muted-foreground">“{idea.hook}”</div>}
      {idea.why && idea.stage === "idea" && <div className="mt-1 text-[11px] text-muted-foreground/80">{idea.why}</div>}
      <div className="mt-2 flex items-center gap-1.5">
        {idea.pillar && <span className="truncate rounded-full bg-[var(--carib)]/15 px-2 py-0.5 text-[10px] text-[var(--carib)]">{idea.pillar}</span>}
        {idea.source === "claude" && <Sparkles className="size-3 text-[var(--seafoam)]" />}
        <div className="flex-1" />
        {idea.stage === "filming" && (
          <button onClick={() => go("#/projects")} className="text-[11px] text-muted-foreground hover:text-foreground">import video</button>
        )}
        {next && (
          <button onClick={() => onMove(next)} className="flex items-center gap-0.5 rounded-full bg-[var(--seafoam)]/15 px-2 py-0.5 text-[11px] text-[var(--seafoam)] hover:bg-[var(--seafoam)]/25">
            {next === "filming" ? "film it" : next === "editing" ? "filmed" : "posted"} <ArrowRight className="size-3" />
          </button>
        )}
      </div>
    </div>
  )
}

function AddIdea({ pillars, onAdd, onClose }: { pillars: string[]; onAdd: (i: Partial<Idea>) => void; onClose: () => void }) {
  const [title, setTitle] = useState("")
  const [hook, setHook] = useState("")
  const [pillar, setPillar] = useState(pillars[0] ?? "")
  return (
    <div className="mb-4 grid gap-2 rounded-xl border border-border/70 p-3 md:grid-cols-[1fr_1fr_200px_auto]">
      <Input autoFocus value={title} onChange={(e) => setTitle(e.target.value)} placeholder="What's the video? e.g. hidden cenote with no crowds" />
      <Input value={hook} onChange={(e) => setHook(e.target.value)} placeholder="First line you'll say (optional)" />
      <select value={pillar} onChange={(e) => setPillar(e.target.value)} className="h-9 rounded-md border border-input bg-transparent px-2 text-sm">
        {pillars.map((p) => <option key={p} value={p}>{p}</option>)}
      </select>
      <div className="flex gap-1">
        <Button disabled={!title.trim()} onClick={() => onAdd({ title, hook, pillar })}>Add</Button>
        <Button variant="ghost" size="icon" onClick={onClose}><X /></Button>
      </div>
    </div>
  )
}

export function StatsDialog({ task, onClose, onSaved }: { task: { ref?: string | number; platform?: string; title?: string }; onClose: () => void; onSaved: () => void }) {
  const fields: [keyof Stats, string][] = useMemo(() => [["views", "Views"], ["likes", "Likes"], ["comments", "Comments"], ["shares", "Shares"],
    ["saves", "Saves"], ["follows", "New followers"], ["watch_pct", "Avg % watched"]], [])
  const [vals, setVals] = useState<Record<string, string>>({})
  const [err, setErr] = useState<string | null>(null)
  const plat = task.platform as keyof typeof PLAT_LABEL
  return (
    <div className="fixed inset-0 z-50 grid place-items-center bg-black/60 backdrop-blur-sm" onClick={onClose}>
      <div className="w-[440px] rounded-2xl border border-border bg-card p-6 shadow-2xl" onClick={(e) => e.stopPropagation()}>
        <div className="text-lg font-semibold">Log numbers · {PLAT_LABEL[plat]}</div>
        <p className="mt-1 text-xs text-muted-foreground">Open the post's analytics in the {PLAT_LABEL[plat]} app and copy what you see. Leave anything you can't find blank.</p>
        <div className="mt-4 grid grid-cols-2 gap-3">
          {fields.map(([key, label]) => (
            <label key={key} className="text-xs text-muted-foreground">{label}
              <Input className="mt-1" inputMode="numeric" value={vals[key] ?? ""} onChange={(e) => setVals({ ...vals, [key]: e.target.value })} />
            </label>
          ))}
        </div>
        {err && <div className="mt-2 text-sm text-[var(--coral)]">{err}</div>}
        <div className="mt-5 flex justify-end gap-2">
          <Button variant="ghost" onClick={onClose}>Cancel</Button>
          <Button disabled={!vals.views} onClick={async () => {
            try { await social.logStats(String(task.ref), plat, vals as unknown as Stats); onSaved() } catch (e) { setErr((e as Error).message) }
          }}>Save</Button>
        </div>
      </div>
    </div>
  )
}
