import { useEffect, useState } from "react"
import { Upload, Sparkles, FileText, Copy, Check, Plus, Trash2, Mail } from "lucide-react"
import { Input } from "@/components/ui/input"
import { Textarea } from "@/components/ui/textarea"
import { Button } from "@/components/ui/button"
import { pickFile, pollJob } from "@/lib/api"
import { social, PLATS, PLAT_LABEL, PLAT_COLOR, k, pct, copyText, type Insights, type Profile, type Plat, type Pitch, type Coach } from "@/lib/social"
import { SiriOrb, SmoothButton, ORB_COLORS } from "@/components/studio/shims"
import { cn } from "@/lib/utils"

type Tab = "numbers" | "deals" | "setup"

export default function Growth({ tab, go }: { tab: Tab; go: (h: string) => void }) {
  const [profile, setProfile] = useState<Profile | null>(null)
  useEffect(() => { social.profile().then(setProfile).catch(() => {}) }, [])
  const save = async (patch: Partial<Profile>) => setProfile(await social.saveProfile(patch))
  return (
    <div className="h-full min-h-0 overflow-y-auto">
      <div className="mx-auto max-w-[1200px] space-y-5 p-6">
        <div className="flex flex-wrap items-end justify-between gap-3">
          <div>
            <div className="text-3xl font-extrabold tracking-tight">Growth</div>
            <div className="text-sm text-muted-foreground">All your platforms in one place, what's working, and the numbers that get you brand deals.</div>
          </div>
          <div className="flex gap-1 rounded-full bg-muted/50 p-1 text-sm">
            {([["numbers", "Numbers"], ["deals", "Brand deals"], ["setup", "My accounts"]] as [Tab, string][]).map(([t, l]) => (
              <button key={t} onClick={() => go(t === "numbers" ? "#/growth" : `#/growth/${t}`)}
                className={cn("rounded-full px-4 py-1.5", tab === t ? "bg-card text-foreground shadow" : "text-muted-foreground")}>{l}</button>
            ))}
          </div>
        </div>
        {tab === "numbers" && <Numbers profile={profile} />}
        {tab === "deals" && profile && <Deals profile={profile} save={save} />}
        {tab === "setup" && profile && <Setup profile={profile} save={save} />}
      </div>
    </div>
  )
}

const Card = ({ title, children, className }: { title?: string; children: React.ReactNode; className?: string }) => (
  <section className={cn("rounded-2xl border border-border/70 bg-card/60 p-5", className)}>
    {title && <div className="mb-3 text-xs font-semibold uppercase tracking-[0.18em] text-muted-foreground">{title}</div>}
    {children}
  </section>
)

const Bar = ({ label, value, max, right, color = "var(--seafoam)" }: { label: string; value: number; max: number; right: string; color?: string }) => (
  <div className="flex items-center gap-3 text-sm">
    <div className="w-40 shrink-0 truncate">{label}</div>
    <div className="h-2.5 flex-1 overflow-hidden rounded-full bg-muted/60"><div className="h-full rounded-full" style={{ width: `${Math.max(3, (value / Math.max(max, 1)) * 100)}%`, background: color }} /></div>
    <div className="w-28 shrink-0 text-right text-xs tabular-nums text-muted-foreground">{right}</div>
  </div>
)

function Spark({ pts, color }: { pts: { n: number }[]; color: string }) {
  if (pts.length < 2) return <div className="h-8 text-[11px] text-muted-foreground">update weekly to see a line</div>
  const ns = pts.map((p) => p.n), lo = Math.min(...ns), hi = Math.max(...ns)
  const d = ns.map((n, i) => `${(i / (ns.length - 1)) * 100},${30 - ((n - lo) / Math.max(hi - lo, 1)) * 28}`).join(" ")
  return <svg viewBox="0 0 100 32" preserveAspectRatio="none" className="h-8 w-full"><polyline points={d} fill="none" stroke={color} strokeWidth="2" vectorEffect="non-scaling-stroke" /></svg>
}

const HOWTO: Record<Plat, string> = {
  tiktok: "TikTok Studio on a computer → Analytics → Content → Download data (CSV).",
  instagram: "Meta Business Suite → Insights → Content → Export data (CSV).",
  facebook: "Meta Business Suite → Insights → Content → Export data, with Facebook selected.",
  youtube: "YouTube Studio → Analytics → Advanced mode → Content tab → Export current view → CSV.",
  pinterest: "Pinterest Analytics → Overview → Export (CSV) at the top right.",
}

function Numbers({ profile }: { profile: Profile | null }) {
  const [ins, setIns] = useState<Insights | null>(null)
  const [plat, setPlat] = useState<Plat>("tiktok")
  const [msg, setMsg] = useState<string | null>(null)
  const [coachBusy, setCoachBusy] = useState(false)
  const [coach, setCoach] = useState<Coach | null>(null)
  const load = () => social.insights().then(setIns).catch((e) => setMsg((e as Error).message))
  useEffect(() => { load() }, [])
  useEffect(() => { if (profile?.last_coach) setCoach(profile.last_coach) }, [profile])

  const importFile = async () => {
    const f = await pickFile(".csv,text/csv")
    if (!f) return
    setMsg("Reading…")
    try { const r = await social.importCsv(f, plat); setMsg(`Added ${r.added} posts and updated ${r.updated} from ${PLAT_LABEL[plat]}.`); load() }
    catch (e) { setMsg((e as Error).message) }
  }
  const runCoach = async () => {
    setCoachBusy(true); setMsg(null)
    try { const j = await social.coach(); setCoach((await pollJob(j.id, () => {})).result as unknown as Coach) }
    catch (e) { setMsg((e as Error).message) }
    setCoachBusy(false)
  }

  const t = ins?.totals && "views" in ins.totals ? ins.totals : null
  return (
    <div className="space-y-5">
      <div className="grid grid-cols-2 gap-3 md:grid-cols-5">
        {[["Total views", t ? k(t.views) : "–"], ["Posts measured", t ? String(t.posts) : "0"], ["Typical views", t ? k(t.median_views) : "–"],
          ["Engagement", t ? pct(t.engagement) : "–"], ["Save + share", t ? pct(t.save_share) : "–"]].map(([l, v]) => (
          <div key={l} className="rounded-2xl border border-border/70 bg-card/60 px-4 py-3">
            <div className="text-[10px] uppercase tracking-wider text-muted-foreground">{l}</div>
            <div className="text-2xl font-extrabold tabular-nums">{v}</div>
          </div>
        ))}
      </div>

      <div className="grid gap-5 lg:grid-cols-[1.2fr_1fr]">
        <Card title="What your numbers say">
          <ul className="space-y-2.5">
            {ins?.cards.map((c, i) => <li key={i} className="flex gap-2 text-sm leading-relaxed"><Sparkles className="mt-1 size-3.5 shrink-0 text-[var(--seafoam)]" />{c.text}</li>)}
          </ul>
          <div className="mt-4 border-t border-border/60 pt-4">
            <div className="flex items-center gap-3">
              {coachBusy && <SiriOrb size="36px" state="thinking" colors={ORB_COLORS} />}
              <SmoothButton loading={coachBusy} onClick={runCoach}><Sparkles /> {coachBusy ? "Reading your numbers…" : "Make my plan for this week"}</SmoothButton>
            </div>
            {coach && (
              <div className="mt-3 space-y-2 text-sm">
                <div className="font-semibold">{coach.headline}</div>
                <ol className="list-decimal space-y-1 pl-5">{coach.actions.map((a, i) => <li key={i}>{a}</li>)}</ol>
                <div className="text-muted-foreground"><b className="text-foreground">Keep:</b> {coach.keep_doing}</div>
                <div className="text-muted-foreground"><b className="text-foreground">Stop:</b> {coach.stop_doing}</div>
              </div>
            )}
          </div>
        </Card>
        <Card title="Bring in your numbers">
          <p className="text-sm text-muted-foreground">Every platform lets you download your post numbers as a CSV. Drop them in here weekly and Studio learns what works.</p>
          <div className="mt-3 flex flex-wrap gap-1.5">
            {PLATS.map((p) => (
              <button key={p} onClick={() => setPlat(p)} className={cn("rounded-full border px-3 py-1 text-xs", plat === p ? "text-foreground" : "border-border text-muted-foreground")}
                style={plat === p ? { borderColor: PLAT_COLOR[p] } : undefined}>{PLAT_LABEL[p]}</button>
            ))}
          </div>
          <p className="mt-3 text-xs text-muted-foreground">{HOWTO[plat]}</p>
          <Button className="mt-3" onClick={importFile}><Upload /> Import {PLAT_LABEL[plat]} CSV</Button>
          {msg && <div className="mt-2 text-sm">{msg}</div>}
          <p className="mt-3 text-[11px] text-muted-foreground">Or log numbers per post from the Post page. Live syncing needs each platform's developer approval; Instagram and Facebook are the first ones worth applying for.</p>
        </Card>
      </div>

      {ins && ins.rows > 0 && (
        <div className="grid gap-5 lg:grid-cols-2">
          <Card title="By platform">
            <div className="space-y-2.5">{ins.platforms.map((p) => <Bar key={p.platform} label={PLAT_LABEL[p.platform]} value={p.median_views} max={ins.platforms[0].median_views} color={PLAT_COLOR[p.platform]} right={`${k(p.median_views)} · ${pct(p.engagement)}`} />)}</div>
            <div className="mt-2 text-[11px] text-muted-foreground">typical views per post · engagement rate</div>
          </Card>
          <Card title="By content pillar">
            {ins.pillars.length === 0 ? <div className="text-sm text-muted-foreground">Tag posts with a pillar to see which topics grow you.</div> :
              <div className="space-y-2.5">{ins.pillars.map((p) => <Bar key={p.pillar} label={p.pillar} value={p.median_views} max={ins.pillars[0].median_views} right={`${k(p.median_views)} · ${p.posts} posts`} />)}</div>}
          </Card>
          <Card title="Best days to post">
            <div className="space-y-2.5">{ins.weekdays.map((d) => <Bar key={d.day} label={d.day} value={d.median_views} max={ins.weekdays[0]?.median_views ?? 1} color="var(--carib)" right={`${k(d.median_views)} · ${d.posts} posts`} />)}</div>
          </Card>
          <Card title="Top videos">
            <ol className="space-y-2">{ins.top.map((p, i) => (
              <li key={i} className="flex items-center gap-3 text-sm"><span className="w-5 text-muted-foreground">{i + 1}</span><span className="min-w-0 flex-1 truncate">{p.title}</span>
                <span className="text-xs text-muted-foreground">{PLAT_LABEL[p.platform]}</span><span className="w-16 text-right font-semibold tabular-nums">{k(p.views)}</span></li>
            ))}</ol>
          </Card>
        </div>
      )}
      {ins && ins.followers.length > 0 && (
        <Card title="Followers">
          <div className="grid gap-4 md:grid-cols-3 xl:grid-cols-5">
            {ins.followers.map((f) => (
              <div key={f.platform}>
                <div className="flex items-baseline justify-between text-sm"><span>{PLAT_LABEL[f.platform]}</span><b className="tabular-nums">{k(f.now)}</b></div>
                <Spark pts={f.points} color={PLAT_COLOR[f.platform]} />
                <div className={cn("text-[11px]", f.change_30d >= 0 ? "text-[var(--seafoam)]" : "text-[var(--coral)]")}>{f.change_30d >= 0 ? "+" : ""}{k(f.change_30d)} in 30 days</div>
              </div>
            ))}
          </div>
        </Card>
      )}
    </div>
  )
}

const STATUSES: Pitch["status"][] = ["to pitch", "pitched", "replied", "booked", "passed"]

function Deals({ profile, save }: { profile: Profile; save: (p: Partial<Profile>) => Promise<void> }) {
  const [pitches, setPitches] = useState<Pitch[]>(profile.pitches)
  const [brand, setBrand] = useState("")
  const [about, setAbout] = useState("")
  const [idea, setIdea] = useState("")
  const [mail, setMail] = useState<{ subject: string; body: string; source: string } | null>(null)
  const [busy, setBusy] = useState(false)
  const [copied, setCopied] = useState(false)
  const [err, setErr] = useState<string | null>(null)
  const [kit, setKit] = useState<Partial<Profile>>({})
  const f = { ...profile, ...kit }
  const savePitches = (l: Pitch[]) => { setPitches(l); save({ pitches: l }) }

  const write = async () => {
    setBusy(true); setErr(null)
    try {
      const r = await social.pitch(brand, about, idea)
      setMail(r.pitch ?? ((await pollJob(r.id!, () => {})).result as unknown as { subject: string; body: string; source: string }))
      if (!pitches.some((p) => p.brand.toLowerCase() === brand.toLowerCase()))
        savePitches([...pitches, { brand, contact: "", status: "to pitch", follow_up: "", notes: about }])
    } catch (e) { setErr((e as Error).message) }
    setBusy(false)
  }
  const kitField = (key: keyof Profile, label: string, rows = 2, ph = "") => (
    <label className="block text-xs text-muted-foreground">{label}
      <Textarea rows={rows} className="mt-1" placeholder={ph} value={String(f[key] ?? "")} onChange={(e) => setKit({ ...kit, [key]: e.target.value })} onBlur={() => save({ [key]: f[key] } as Partial<Profile>)} />
    </label>
  )

  return (
    <div className="grid gap-5 lg:grid-cols-[1.2fr_1fr]">
      <div className="space-y-5">
        <Card title="Pitch tracker">
          <table className="w-full text-sm">
            <thead><tr className="text-left text-[11px] uppercase tracking-wider text-muted-foreground"><th className="pb-2">Brand</th><th>Contact</th><th>Status</th><th>Follow up</th><th>$</th><th /></tr></thead>
            <tbody>
              {pitches.map((p, i) => {
                const set = (v: Partial<Pitch>) => setPitches(pitches.map((x, j) => j === i ? { ...x, ...v } : x))
                return (
                  <tr key={i} className="border-t border-border/50">
                    <td className="py-1.5 pr-2"><Input value={p.brand} onChange={(e) => set({ brand: e.target.value })} onBlur={() => savePitches(pitches)} /></td>
                    <td className="pr-2"><Input value={p.contact} placeholder="email or @" onChange={(e) => set({ contact: e.target.value })} onBlur={() => savePitches(pitches)} /></td>
                    <td className="pr-2"><select value={p.status} onChange={(e) => savePitches(pitches.map((x, j) => j === i ? { ...x, status: e.target.value as Pitch["status"] } : x))}
                      className="h-9 rounded-md border border-input bg-transparent px-2 text-sm">{STATUSES.map((s) => <option key={s}>{s}</option>)}</select></td>
                    <td className="pr-2"><Input type="date" value={p.follow_up} onChange={(e) => savePitches(pitches.map((x, j) => j === i ? { ...x, follow_up: e.target.value } : x))} /></td>
                    <td className="w-20 pr-2"><Input value={p.amount ?? ""} placeholder="–" onChange={(e) => set({ amount: e.target.value })} onBlur={() => savePitches(pitches)} /></td>
                    <td><button onClick={() => savePitches(pitches.filter((_, j) => j !== i))} className="text-muted-foreground hover:text-foreground" aria-label="Remove"><Trash2 className="size-4" /></button></td>
                  </tr>
                )
              })}
            </tbody>
          </table>
          <Button variant="ghost" size="sm" className="mt-2" onClick={() => setPitches([...pitches, { brand: "", contact: "", status: "to pitch", follow_up: "", notes: "" }])}><Plus /> Add a brand</Button>
          <p className="mt-1 text-[11px] text-muted-foreground">Set a follow-up date and it lands on your Today list that morning.</p>
        </Card>
        <Card title="Write a pitch">
          <div className="grid gap-2">
            <Input value={brand} onChange={(e) => setBrand(e.target.value)} placeholder="Brand, e.g. Selina, Away, a boutique hotel in Tulum" />
            <Textarea rows={2} value={about} onChange={(e) => setAbout(e.target.value)} placeholder="What you know or love about them (Claude only uses what you write here)" />
            <Input value={idea} onChange={(e) => setIdea(e.target.value)} placeholder="Your content idea for them (optional)" />
            <div className="flex items-center gap-3">
              {busy && <SiriOrb size="32px" state="thinking" colors={ORB_COLORS} />}
              <SmoothButton loading={busy} disabled={!brand.trim()} onClick={write}><Mail /> {busy ? "Writing…" : "Write the email"}</SmoothButton>
            </div>
          </div>
          {err && <div className="mt-2 text-sm text-[var(--coral)]">{err}</div>}
          {mail && (
            <div className="mt-4 rounded-xl bg-muted/40 p-3">
              <div className="text-sm font-semibold">{mail.subject}</div>
              <Textarea rows={10} className="mt-2" value={mail.body} onChange={(e) => setMail({ ...mail, body: e.target.value })} />
              <Button size="sm" className="mt-2" onClick={async () => { await copyText(`Subject: ${mail.subject}\n\n${mail.body}`); setCopied(true); setTimeout(() => setCopied(false), 1500) }}>
                {copied ? <Check /> : <Copy />} Copy email</Button>
              <span className="ml-2 text-[11px] text-muted-foreground">Attach your media kit PDF before sending.</span>
            </div>
          )}
        </Card>
      </div>
      <Card title="Media kit">
        <p className="text-sm text-muted-foreground">One page with your followers, typical views, engagement and top videos, pulled from your numbers. It opens in your browser: File → Print → Save as PDF.</p>
        <div className="mt-3 flex gap-2">
          <Button onClick={() => social.mediaKit()}><FileText /> Make my media kit</Button>
          <a className="self-center text-xs text-muted-foreground underline-offset-2 hover:underline" href="/api/social/mediakit" target="_blank" rel="noreferrer">preview here</a>
        </div>
        <div className="mt-4 space-y-3">
          <label className="block text-xs text-muted-foreground">Tagline<Input className="mt-1" value={f.tagline} onChange={(e) => setKit({ ...kit, tagline: e.target.value })} onBlur={() => save({ tagline: f.tagline })} /></label>
          {kitField("audience", "Audience (who watches: age, where, what they want)", 2, "e.g. Women 22-35 in the US planning their first big trip; mostly from TikTok")}
          {kitField("past_brands", "Brands you've worked with", 2)}
          {kitField("services", "Ways to work together", 3, "e.g. Dedicated TikTok + Reel, hotel stay content, trip itinerary series, event coverage")}
          {kitField("rates", "Rates (leave blank to share on request)", 2)}
          <div className="grid grid-cols-2 gap-2">
            <label className="block text-xs text-muted-foreground">Email for brands<Input className="mt-1" value={f.email} onChange={(e) => setKit({ ...kit, email: e.target.value })} onBlur={() => save({ email: f.email })} /></label>
            <label className="block text-xs text-muted-foreground">Website<Input className="mt-1" value={f.website} onChange={(e) => setKit({ ...kit, website: e.target.value })} onBlur={() => save({ website: f.website })} /></label>
          </div>
        </div>
      </Card>
    </div>
  )
}

function Setup({ profile, save }: { profile: Profile; save: (p: Partial<Profile>) => Promise<void> }) {
  const [p, setP] = useState(profile)
  const [pillars, setPillars] = useState(profile.pillars.join("\n"))
  const [saved, setSaved] = useState(false)
  const commit = async () => {
    await save({ handles: p.handles, followers: p.followers, goal_per_week: Number(p.goal_per_week) || 5, platforms_on: p.platforms_on,
      pillars: pillars.split("\n").map((x) => x.trim()).filter(Boolean), location: p.location, name: p.name })
    setSaved(true); setTimeout(() => setSaved(false), 1500)
  }
  return (
    <div className="grid gap-5 lg:grid-cols-[1.3fr_1fr]">
      <Card title="Accounts and followers">
        <p className="mb-3 text-xs text-muted-foreground">Update follower counts once a week (your Today list reminds you). That's your growth line and your media kit numbers.</p>
        <div className="space-y-2">
          {PLATS.map((pl) => (
            <div key={pl} className="grid grid-cols-[24px_130px_1fr_120px] items-center gap-2">
              <input type="checkbox" checked={p.platforms_on.includes(pl)} className="size-4 accent-[var(--seafoam)]"
                onChange={(e) => setP({ ...p, platforms_on: e.target.checked ? [...p.platforms_on, pl] : p.platforms_on.filter((x) => x !== pl) })} />
              <span className="text-sm" style={{ color: PLAT_COLOR[pl] }}>{PLAT_LABEL[pl]}</span>
              <Input placeholder="@handle" value={p.handles[pl]} onChange={(e) => setP({ ...p, handles: { ...p.handles, [pl]: e.target.value } })} />
              <Input placeholder="followers" inputMode="numeric" value={p.followers[pl] || ""} onChange={(e) => setP({ ...p, followers: { ...p.followers, [pl]: Number(e.target.value.replace(/\D/g, "")) } })} />
            </div>
          ))}
        </div>
        <p className="mt-2 text-[11px] text-muted-foreground">Ticked platforms get a caption on every new post.</p>
      </Card>
      <Card title="Your plan">
        <label className="block text-xs text-muted-foreground">Posts per week goal<Input className="mt-1 w-24" inputMode="numeric" value={p.goal_per_week} onChange={(e) => setP({ ...p, goal_per_week: Number(e.target.value.replace(/\D/g, "")) })} /></label>
        <label className="mt-3 block text-xs text-muted-foreground">Content pillars (one per line). Ideas, captions and insights are grouped by these.
          <Textarea rows={6} className="mt-1" value={pillars} onChange={(e) => setPillars(e.target.value)} /></label>
        <label className="mt-3 block text-xs text-muted-foreground">Based in<Input className="mt-1" value={p.location} onChange={(e) => setP({ ...p, location: e.target.value })} /></label>
      </Card>
      <div className="lg:col-span-2"><Button onClick={commit}>{saved ? <Check /> : null} {saved ? "Saved" : "Save"}</Button></div>
    </div>
  )
}
