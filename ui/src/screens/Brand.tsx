import { useEffect, useRef, useState } from "react"
import { GraduationCap, Save } from "lucide-react"
import { Progress } from "@/components/ui/progress"
import { Textarea } from "@/components/ui/textarea"
import { api, pollJob, type BrandDoc, type Job } from "@/lib/api"
import { SmoothButton } from "@/components/studio/shims"
import { cn } from "@/lib/utils"

const DOCS: { id: BrandDoc; title: string; sub: string }[] = [
  { id: "about", title: "About me", sub: "Who you are, where you travel, how you talk. Words you use and words you'd never say." },
  { id: "strategy", title: "Social strategy", sub: "The one person you make videos for, what you talk about, and what each video should do." },
  { id: "style", title: "My editing style", sub: "Pacing, hooks, captions, graphics and colors with exact values. Learn my style writes this for you." },
]

/** Brand brain: three notes every AI step reads, plus "Learn my style" from reels Cole loves. */
export default function Brand() {
  const [docs, setDocs] = useState<Record<BrandDoc, string> | null>(null)
  const [tab, setTab] = useState<BrandDoc>("about")
  const [dirty, setDirty] = useState(false)
  const [saved, setSaved] = useState(false)
  const [look, setLook] = useState<Record<string, unknown> | null>(null)
  const [links, setLinks] = useState("")
  const [job, setJob] = useState<Job | null>(null)
  const [msg, setMsg] = useState<{ ok: boolean; text: string } | null>(null)
  const timer = useRef<number | undefined>(undefined)

  const load = () => api.brand().then((b) => { setDocs(b.docs); setLook(b.look) })
  useEffect(() => { load() }, [])

  const edit = (v: string) => {
    if (!docs) return
    const next = { ...docs, [tab]: v }
    setDocs(next); setDirty(true); setSaved(false)
    window.clearTimeout(timer.current)
    timer.current = window.setTimeout(async () => { await api.saveBrand({ [tab]: v }); setDirty(false); setSaved(true) }, 800)
  }

  const learn = async () => {
    const urls = links.split(/\s+/).filter((u) => u.startsWith("http"))
    setMsg(null)
    try {
      const j = await api.learn(urls)
      setJob(j)
      const done = await pollJob(j.id, setJob)
      const r = done.result as { studied: number; skipped: string[] }
      await load(); setTab("style")
      setMsg({ ok: true, text: `Studied ${r.studied} reel${r.studied === 1 ? "" : "s"} and wrote your style guide.${r.skipped?.length ? ` Couldn't open ${r.skipped.length}.` : ""} Pick "My look" in any project's Look tab to use it.` })
    } catch (e) { setMsg({ ok: false, text: (e as Error).message }) }
    setJob(null)
  }

  if (!docs) return null
  const meta = DOCS.find((d) => d.id === tab)!
  return (
    <div className="grid h-full min-h-0 grid-cols-[1fr_380px]">
      <section className="flex min-h-0 flex-col gap-3 p-5">
        <div className="flex items-end gap-3">
          <div>
            <div className="font-['Bebas_Neue'] text-3xl tracking-wide">Brand brain</div>
            <p className="text-sm text-muted-foreground">Every AI step reads these notes first: story cut, hook lab, plain-words edits and script coach.</p>
          </div>
          <div className="flex-1" />
          <span className="flex items-center gap-1 text-xs text-muted-foreground"><Save className="size-3.5" />{dirty ? "saving…" : saved ? "saved" : "autosaves"}</span>
        </div>
        <div className="flex gap-1 rounded-lg bg-muted p-1 text-sm">
          {DOCS.map((d) => (
            <button key={d.id} onClick={() => setTab(d.id)}
              className={cn("flex-1 rounded-md py-1.5", tab === d.id ? "bg-card text-foreground shadow" : "text-muted-foreground")}>{d.title}</button>
          ))}
        </div>
        <p className="text-xs text-muted-foreground">{meta.sub}</p>
        <Textarea className="min-h-0 flex-1 resize-none font-mono text-sm leading-relaxed" value={docs[tab]} onChange={(e) => edit(e.target.value)} />
      </section>

      <aside className="flex min-h-0 flex-col gap-4 overflow-y-auto border-l border-border/60 p-5">
        <div className="space-y-2">
          <div className="flex items-center gap-2 text-sm font-medium"><GraduationCap className="size-4 text-[var(--seafoam)]" /> Learn my style</div>
          <p className="text-xs text-muted-foreground">
            Paste 3 to 5 reels whose editing you love, one per line. The app measures each one (shot length, talking speed,
            the first 3 seconds) and shows Claude a few frames. Claude then writes your own style guide. It takes inspiration
            but never copies their shots, words or branding.
          </p>
          <Textarea rows={5} value={links} onChange={(e) => setLinks(e.target.value)} placeholder={"https://www.tiktok.com/t/...\nhttps://www.instagram.com/reel/..."} />
          <SmoothButton className="w-full" loading={!!job} disabled={!links.includes("http")} onClick={learn}>{job ? "Studying…" : "Learn my style"}</SmoothButton>
          {job && <div className="space-y-1"><Progress value={job.progress * 100} /><div className="text-xs text-muted-foreground">{job.stage}</div></div>}
          {msg && <div className={msg.ok ? "text-xs text-[var(--seafoam)]" : "text-xs text-[var(--coral)]"}>{msg.text}</div>}
          <p className="text-[11px] text-muted-foreground">Reels are downloaded to your Mac for study only and stay private.</p>
        </div>
        {look && (
          <div className="space-y-2 rounded-xl border border-border p-3">
            <div className="text-sm font-medium">✦ My look</div>
            <div className="grid grid-cols-2 gap-x-3 gap-y-1 text-xs text-muted-foreground">
              {Object.entries(look).map(([k, v]) => (
                <div key={k} className="flex items-center justify-between gap-2">
                  <span>{k.replace(/_/g, " ")}</span>
                  <span className="flex items-center gap-1 text-foreground">
                    {typeof v === "string" && v.startsWith("#") && <span className="inline-block size-3 rounded-full" style={{ background: v }} />}
                    {String(v)}
                  </span>
                </div>
              ))}
            </div>
          </div>
        )}
      </aside>
    </div>
  )
}
