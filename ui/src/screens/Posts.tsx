import { useEffect, useState } from "react"
import { Copy, Check, ExternalLink, Sparkles, Trash2, Plus, Link2, BarChart3, Info, X, Film, Rocket } from "lucide-react"
import { Input } from "@/components/ui/input"
import { Textarea } from "@/components/ui/textarea"
import { Button } from "@/components/ui/button"
import { api, pollJob, type Project } from "@/lib/api"
import { social, DIRECT, PLATS, PLAT_LABEL, PLAT_COLOR, k, when, toLocalInput, fromLocalInput, copyText,
  type Post, type Plat, type PlatPost, type PlatformInfo, type MetaStatus, type YTStatus } from "@/lib/social"
import { SiriOrb, SmoothButton, ORB_COLORS } from "@/components/studio/shims"
import { StatsDialog } from "@/screens/Today"
import { cn } from "@/lib/utils"

const LIMIT: Record<Plat, number> = { tiktok: 2200, instagram: 2200, facebook: 5000, youtube: 5000, pinterest: 500 }
type Filter = "queue" | "posted" | "all"

const status = (p: Post) => {
  const v = Object.values(p.platforms)
  if (v.length && v.every((x) => x?.status === "posted")) return "posted"
  if (v.some((x) => x?.status === "posted")) return "partly posted"
  return p.when ? "scheduled" : "draft"
}

export default function Posts({ id, go }: { id?: string; go: (h: string) => void }) {
  const [list, setList] = useState<Post[]>([])
  const [filter, setFilter] = useState<Filter>("queue")
  const [info, setInfo] = useState<Record<Plat, PlatformInfo> | null>(null)
  const [picking, setPicking] = useState(false)
  const [err, setErr] = useState<string | null>(null)

  const load = () => social.posts().then(setList).catch((e) => setErr((e as Error).message))
  useEffect(() => { load(); social.platforms().then((r) => setInfo(r.platforms)).catch(() => {}) }, [])

  const own = list.filter((p) => p.source !== "import")
  const shown = own.filter((p) => filter === "all" || (filter === "posted" ? status(p) === "posted" : status(p) !== "posted"))
    .sort((a, b) => (a.when ?? a.created + 1e10) - (b.when ?? b.created + 1e10))
  const current = list.find((p) => p.id === id) ?? (id ? null : shown[0] ?? null)

  return (
    <div className="grid h-full min-h-0 grid-cols-[360px_1fr]">
      <section className="flex min-h-0 flex-col gap-3 overflow-y-auto border-r border-border/60 p-5">
        <div>
          <div className="text-2xl font-extrabold tracking-tight">Post everywhere</div>
          <p className="text-sm text-muted-foreground">One edited video, a caption written for each platform, one schedule. Studio copies the caption and opens the upload page so posting takes seconds.</p>
        </div>
        <SmoothButton onClick={() => setPicking(true)}><Plus /> New post from a video</SmoothButton>
        <div className="flex gap-1 rounded-full bg-muted/50 p-1 text-xs">
          {(["queue", "posted", "all"] as Filter[]).map((f) => (
            <button key={f} onClick={() => setFilter(f)} className={cn("flex-1 rounded-full px-2 py-1 capitalize", filter === f ? "bg-card text-foreground shadow" : "text-muted-foreground")}>{f === "queue" ? "Up next" : f}</button>
          ))}
        </div>
        {shown.length === 0 && <div className="py-6 text-center text-sm text-muted-foreground">{filter === "posted" ? "Nothing posted from Studio yet." : "Nothing queued. Export a video in Projects, then add it here."}</div>}
        <ul className="space-y-1.5">
          {shown.map((p) => (
            <li key={p.id}>
              <button onClick={() => go(`#/post/${p.id}`)} className={cn("flex w-full items-center gap-3 rounded-xl px-2.5 py-2 text-left",
                current?.id === p.id ? "bg-muted" : "hover:bg-muted/60")}>
                <div className="grid size-11 shrink-0 place-items-center overflow-hidden rounded-lg bg-muted">
                  {p.cover ? <img src={api.coverUrl(p.cover)} className="size-full object-cover" alt="" /> : <Film className="size-4 text-muted-foreground" />}
                </div>
                <div className="min-w-0 flex-1">
                  <div className="truncate text-sm font-medium">{p.title}</div>
                  <div className="text-[11px] text-muted-foreground">{p.when ? when(p.when) : "not scheduled"} · {status(p)}</div>
                  <div className="mt-1 flex gap-1">
                    {PLATS.filter((x) => p.platforms[x]).map((x) => (
                      <span key={x} className="size-2 rounded-full" title={PLAT_LABEL[x]}
                        style={{ background: p.platforms[x]?.status === "posted" ? PLAT_COLOR[x] : "transparent", border: `1.5px solid ${PLAT_COLOR[x]}` }} />
                    ))}
                  </div>
                </div>
              </button>
            </li>
          ))}
        </ul>
        {info && <AutoPostNote info={info} />}
      </section>
      <section className="min-h-0 overflow-y-auto p-6">
        {err && <div className="mb-3 text-sm text-[var(--coral)]">{err}</div>}
        {current ? <PostView key={current.id} post={current} info={info} onChange={(p) => setList((l) => l.map((x) => x.id === p.id ? p : x))}
          onDelete={async () => { await social.deletePost(current.id); await load(); go("#/post") }} />
          : <div className="grid h-full place-items-center text-sm text-muted-foreground">Pick a post, or make a new one from an edited video.</div>}
      </section>
      {picking && <PickVideo onClose={() => setPicking(false)} onMade={async (p) => { setPicking(false); await load(); go(`#/post/${p}`) }} />}
    </div>
  )
}

function AutoPostNote({ info }: { info: Record<Plat, PlatformInfo> }) {
  const [open, setOpen] = useState(false)
  return (
    <div className="mt-auto rounded-xl border border-border/60 p-3 text-xs text-muted-foreground">
      <button onClick={() => setOpen(!open)} className="flex w-full items-center gap-1.5 text-left font-medium text-foreground"><Info className="size-3.5" /> About one-click auto-posting</button>
      {open && (
        <div className="mt-2 space-y-2">
          <p>Posting straight from Studio with no upload page needs each platform to approve a developer app. Until then Studio does everything except press the final button.</p>
          {PLATS.map((p) => <p key={p}><b className="text-foreground">{info[p].label}:</b> {info[p].api}</p>)}
        </div>
      )}
    </div>
  )
}

function PickVideo({ onClose, onMade }: { onClose: () => void; onMade: (id: string) => void }) {
  const [projects, setProjects] = useState<Project[] | null>(null)
  const [busy, setBusy] = useState<string | null>(null)
  const [err, setErr] = useState<string | null>(null)
  useEffect(() => {
    api.projects().then(async (l) => {
      const full = await Promise.all(l.slice(0, 30).map((s) => api.project(s.id).catch(() => null)))
      setProjects(full.filter((p): p is Project => !!p && (p.exports?.length ?? 0) > 0))
    }).catch((e) => setErr((e as Error).message))
  }, [])
  const make = async (p: Project) => {
    setBusy(p.id); setErr(null)
    try {
      const r = await social.newPost({ project_id: p.id, video: p.exports[p.exports.length - 1].path })
      const post = r.post ?? ((await pollJob(r.id!, () => {})).result as unknown as Post)
      onMade(post.id)
    } catch (e) { setErr((e as Error).message); setBusy(null) }
  }
  return (
    <div className="fixed inset-0 z-50 grid place-items-center bg-black/60 backdrop-blur-sm" onClick={onClose}>
      <div className="max-h-[80vh] w-[560px] overflow-y-auto rounded-2xl border border-border bg-card p-6 shadow-2xl" onClick={(e) => e.stopPropagation()}>
        <div className="flex items-center justify-between"><div className="text-lg font-semibold">Which video?</div><Button size="icon" variant="ghost" onClick={onClose}><X /></Button></div>
        <p className="text-xs text-muted-foreground">Your exported edits. Studio writes a caption for each platform from what you say in the video.</p>
        {!projects && <div className="grid h-32 place-items-center"><SiriOrb size="50px" state="thinking" colors={ORB_COLORS} /></div>}
        {projects?.length === 0 && <div className="py-6 text-sm text-muted-foreground">No exported videos yet. Open a project and hit Export first.</div>}
        <div className="mt-3 grid grid-cols-2 gap-3">
          {projects?.map((p) => {
            const ex = p.exports[p.exports.length - 1]
            return (
              <button key={p.id} disabled={!!busy} onClick={() => make(p)} className="overflow-hidden rounded-xl border border-border/70 text-left hover:border-[var(--seafoam)]">
                <div className="aspect-[9/12] bg-muted">{ex.cover ? <img src={api.coverUrl(ex.cover)} className="size-full object-cover" alt="" /> : <img src={api.thumbUrl(p.id)} className="size-full object-cover" alt="" />}</div>
                <div className="p-2 text-sm font-medium">{busy === p.id ? "Writing captions…" : p.name}</div>
              </button>
            )
          })}
        </div>
        {err && <div className="mt-2 text-sm text-[var(--coral)]">{err}</div>}
      </div>
    </div>
  )
}

function PostView({ post, info, onChange, onDelete }: { post: Post; info: Record<Plat, PlatformInfo> | null; onChange: (p: Post) => void; onDelete: () => void }) {
  const [p, setP] = useState(post)
  const [busy, setBusy] = useState(false)
  const [err, setErr] = useState<string | null>(null)
  const [statsFor, setStatsFor] = useState<Plat | null>(null)
  const [meta, setMeta] = useState<MetaStatus | null>(null)
  const [yt, setYt] = useState<YTStatus | null>(null)
  const [viaMetricool, setViaMetricool] = useState(false)
  useEffect(() => {
    social.meta().then(setMeta).catch(() => {}); social.yt().then(setYt).catch(() => {})
    social.profile().then((pr) => setViaMetricool((pr.tiktok_via ?? "metricool") === "metricool")).catch(() => {})
  }, [])
  const canDirect = (pl: Plat) => pl === "youtube" ? !!yt?.connected
    : !!meta?.connected && DIRECT.includes(pl) && (pl !== "instagram" || !!meta.ig_id)
  const publish = async (pl: Plat) => {
    setErr(null); setPlat(pl, { status: "publishing", error: "" })
    try { const job = await social.publish(p.id, pl); const n = (await pollJob(job.id, () => {})).result as unknown as Post; setP(n); onChange(n) }
    catch (e) { const l = await social.posts(); const n = l.find((x) => x.id === p.id); if (n) { setP(n); onChange(n) }; setErr((e as Error).message) }
  }
  const save = async (patch: Parameters<typeof social.updatePost>[1]) => {
    try { const n = await social.updatePost(p.id, patch); setP(n); onChange(n) } catch (e) { setErr((e as Error).message) }
  }
  const setPlat = (pl: Plat, v: Partial<PlatPost>) => setP((x) => ({ ...x, platforms: { ...x.platforms, [pl]: { ...x.platforms[pl]!, ...v } } }))
  const rewrite = async () => {
    setBusy(true); setErr(null)
    try { const job = await social.rewrite(p.id); const n = (await pollJob(job.id, () => {})).result as unknown as Post; setP(n); onChange(n) }
    catch (e) { setErr((e as Error).message) }
    setBusy(false)
  }
  const on = PLATS.filter((x) => p.platforms[x])
  const off = PLATS.filter((x) => !p.platforms[x])

  return (
    <div className="mx-auto grid max-w-[1100px] gap-6 xl:grid-cols-[300px_1fr]">
      <div className="space-y-3">
        {p.video ? <video src={social.videoUrl(p.id)} controls className="aspect-[9/16] w-full rounded-2xl bg-black object-contain" />
          : <div className="grid aspect-[9/16] place-items-center rounded-2xl bg-muted text-sm text-muted-foreground">no video file</div>}
        <Input value={p.title} onChange={(e) => setP({ ...p, title: e.target.value })} onBlur={() => save({ title: p.title })} />
        <label className="block text-xs text-muted-foreground">Post time (all platforms)
          <Input type="datetime-local" className="mt-1" value={toLocalInput(p.when)}
            onChange={(e) => { const w = fromLocalInput(e.target.value); setP({ ...p, when: w }); save({ when: w }) }} />
        </label>
        <p className="text-[11px] text-muted-foreground">It shows up on your Today list at that time. To have a platform post it while you sleep, use that platform's own schedule button when Studio opens its upload page.</p>
        <div className="flex gap-2">
          <Button variant="ghost" size="sm" disabled={busy} onClick={rewrite}><Sparkles /> {busy ? "Rewriting…" : "Rewrite captions"}</Button>
          <Button variant="ghost" size="sm" className="text-[var(--coral)]" onClick={onDelete}><Trash2 /> Delete</Button>
        </div>
        {busy && <SiriOrb size="40px" state="thinking" colors={ORB_COLORS} />}
        {p.copy_source && p.copy_source !== "claude" && <p className="text-[11px] text-muted-foreground">These captions are the built-in version. Add your API key in Settings and hit Rewrite for ones written in your voice.</p>}
        {err && <div className="text-sm text-[var(--coral)]">{err}</div>}
      </div>
      <div className="space-y-4">
        {on.map((pl) => (
          <PlatformCard key={pl} pl={pl} v={p.platforms[pl]!} upload={info?.[pl].upload}
            onEdit={(v) => setPlat(pl, v)} onSave={(v) => save({ platforms: { [pl]: v } })}
            onRemove={() => save({ platforms: { [pl]: null } })}
            stats={p.stats[pl]} onStats={() => setStatsFor(pl)}
            onHandoff={() => social.handoff(p.id, pl)}
            direct={canDirect(pl)} hasWhen={!!p.when} onPublish={() => publish(pl)}
            via={pl === "tiktok" && viaMetricool ? "Metricool" : undefined} />
        ))}
        {off.length > 0 && (
          <div className="flex flex-wrap items-center gap-2 text-xs text-muted-foreground">Add:
            {off.map((pl) => <Button key={pl} size="sm" variant="ghost" onClick={() => save({ platforms: { [pl]: { caption: p.platforms[on[0]]?.caption ?? p.title, status: "draft", url: "" } } })}><Plus /> {PLAT_LABEL[pl]}</Button>)}
          </div>
        )}
      </div>
      {statsFor && <StatsDialog task={{ ref: p.id, platform: statsFor }} onClose={() => setStatsFor(null)}
        onSaved={async () => { setStatsFor(null); const l = await social.posts(); const n = l.find((x) => x.id === p.id); if (n) { setP(n); onChange(n) } }} />}
    </div>
  )
}

function PlatformCard({ pl, v, upload, onEdit, onSave, onRemove, onHandoff, stats, onStats, direct, hasWhen, onPublish, via }: {
  pl: Plat; v: PlatPost; upload?: string; onEdit: (v: Partial<PlatPost>) => void; onSave: (v: Partial<PlatPost>) => void
  onRemove: () => void; onHandoff: () => Promise<unknown>; stats?: { views?: number; likes?: number; saves?: number }; onStats: () => void
  direct: boolean; hasWhen: boolean; onPublish: () => void; via?: string
}) {
  const [copied, setCopied] = useState<string | null>(null)
  const [opened, setOpened] = useState(false)
  const copy = async (what: string, text: string) => { await copyText(text); setCopied(what); setTimeout(() => setCopied(null), 1600) }
  const posted = v.status === "posted"
  const over = v.caption.length > LIMIT[pl]
  return (
    <div className="rounded-2xl border border-border/70 bg-card/60 p-4" style={{ borderLeft: `3px solid ${PLAT_COLOR[pl]}` }}>
      <div className="mb-2 flex items-center gap-2">
        <div className="font-semibold">{PLAT_LABEL[pl]}</div>
        <span className={cn("rounded-full px-2 py-0.5 text-[10px] uppercase tracking-wider", posted ? "bg-[var(--seafoam)]/20 text-[var(--seafoam)]" : "bg-muted text-muted-foreground")}>{posted ? "posted" : "not posted"}</span>
        <div className="flex-1" />
        {!posted && <button onClick={onRemove} className="text-[11px] text-muted-foreground hover:text-foreground">skip this one</button>}
      </div>
      {(pl === "youtube" || pl === "pinterest") && (
        <div className="mb-2 flex gap-2">
          <Input value={v.title ?? ""} placeholder="Title" onChange={(e) => onEdit({ title: e.target.value })} onBlur={() => onSave({ title: v.title })} />
          <Button variant="ghost" size="icon" onClick={() => copy("title", v.title ?? "")} aria-label="Copy title">{copied === "title" ? <Check /> : <Copy />}</Button>
        </div>
      )}
      {pl === "pinterest" && (
        <Input className="mb-2" value={v.link ?? ""} placeholder="Link the pin goes to (your website or booking page)" onChange={(e) => onEdit({ link: e.target.value })} onBlur={() => onSave({ link: v.link })} />
      )}
      <Textarea rows={pl === "pinterest" ? 4 : 5} value={v.caption} onChange={(e) => onEdit({ caption: e.target.value })} onBlur={() => onSave({ caption: v.caption })} />
      <div className={cn("mt-1 text-right text-[10px]", over ? "text-[var(--coral)]" : "text-muted-foreground")}>{v.caption.length}/{LIMIT[pl]}</div>
      {v.note && <div className="mt-2 rounded-lg bg-[var(--carib)]/10 px-3 py-2 text-xs text-[var(--carib)]">{v.note}</div>}
      {v.error && <div className="mt-2 rounded-lg bg-[var(--coral)]/10 px-3 py-2 text-xs text-[var(--coral)]">Last try failed: {v.error}</div>}
      {v.status === "publishing" && <div className="mt-2 text-xs text-[var(--seafoam)]">Posting from Studio… this can take a couple of minutes while {PLAT_LABEL[pl]} processes the video.</div>}
      {!posted && direct && v.status !== "publishing" && (
        <div className="mt-2 flex flex-wrap items-center gap-3">
          <Button size="sm" onClick={onPublish}><Rocket /> Post to {PLAT_LABEL[pl]} now</Button>
          <label className="flex items-center gap-1.5 text-xs text-muted-foreground">
            <input type="checkbox" className="size-3.5 accent-[var(--seafoam)]" checked={!!v.auto} onChange={(e) => onSave({ auto: e.target.checked, error: "" })} />
            Post automatically at the scheduled time{hasWhen ? "" : " (set a post time first)"}
          </label>
        </div>
      )}
      {v.auto && !posted && <p className="mt-1 text-[11px] text-muted-foreground">Studio has to be open at that time (it can sit in the background).</p>}
      {!posted && v.status !== "publishing" && (
        <div className="mt-2 flex flex-wrap items-center gap-2">
          <Button size="sm" variant={direct ? "ghost" : "default"} onClick={async () => { await copyText(v.caption); setCopied("cap"); await onHandoff(); setOpened(true) }}>
            {copied === "cap" ? <Check /> : <ExternalLink />} Copy caption & open {via ?? PLAT_LABEL[pl]}
          </Button>
          {upload && <a href={upload} target="_blank" rel="noreferrer" className="text-[11px] text-muted-foreground underline-offset-2 hover:underline">upload page</a>}
        </div>
      )}
      {(opened || posted) && (
        <div className="mt-3 flex items-center gap-2 rounded-xl bg-muted/40 p-2">
          <Link2 className="size-4 shrink-0 text-muted-foreground" />
          <Input value={v.url} placeholder="Paste the live link once it's up" onChange={(e) => onEdit({ url: e.target.value })} onBlur={() => onSave({ url: v.url })} />
          {!posted && <Button size="sm" variant="ghost" className="shrink-0 text-[var(--seafoam)]" onClick={() => onSave({ status: "posted", url: v.url })}><Check /> Mark posted</Button>}
        </div>
      )}
      {opened && !posted && <p className="mt-2 text-[11px] text-muted-foreground">{via
        ? `The video is selected in Finder. In ${via}'s planner, pick the date, choose TikTok, drag the video in, paste the caption (it's on your clipboard) and schedule it. Paste the live TikTok link here once it's up.`
        : "The video is selected in Finder: drag it into the upload page, paste the caption (it's on your clipboard), then post or schedule it there."}</p>}
      {posted && (
        <div className="mt-2 flex items-center gap-3 text-xs text-muted-foreground">
          {stats?.views ? <span>{k(stats.views)} views · {k(stats.likes)} likes · {k(stats.saves)} saves</span> : <span>No numbers yet.</span>}
          <button onClick={onStats} className="flex items-center gap-1 text-[var(--seafoam)]"><BarChart3 className="size-3.5" /> {stats?.views ? "Update" : "Log"} numbers</button>
          <button onClick={() => onSave({ status: "draft" })} className="ml-auto hover:text-foreground">undo posted</button>
        </div>
      )}
    </div>
  )
}
