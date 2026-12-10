import { useState } from "react"
import { FolderSearch, Plus, Trash2, Wand2 } from "lucide-react"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { Slider } from "@/components/ui/slider"
import { Switch } from "@/components/ui/switch"
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs"
import { Textarea } from "@/components/ui/textarea"
import { Progress } from "@/components/ui/progress"
import { api, fmt, pollJob, type Job, type Project, type Style } from "@/lib/api"
import { SmoothButton, VideoAmbient } from "./shims"
import { cn } from "@/lib/utils"

const CAPTION_COLORS = ["#FFFFFF", "#FFF4B8", "#62E8C4"]
const KICKER_COLORS = ["#62E8C4", "#FF6F61", "#00AAE4", "#FFF4B8"]

export default function StylePanel({ project, update, onReload }: { project: Project; update: (p: Partial<Project>) => void; onReload: () => Promise<void> }) {
  const st = project.style
  const setStyle = (patch: Partial<Style>) => update({ style: { ...st, ...patch } })
  const setHook = (patch: Partial<Project["hook"]>) => update({ hook: { ...project.hook, ...patch } })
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
    <aside className="flex min-h-0 flex-col border-l border-border/60">
      <Tabs defaultValue="look" className="flex min-h-0 flex-1 flex-col">
        <TabsList className="mx-4 mt-4 grid grid-cols-3">
          <TabsTrigger value="look">Look</TabsTrigger>
          <TabsTrigger value="words">Words</TabsTrigger>
          <TabsTrigger value="export">Export</TabsTrigger>
        </TabsList>

        <TabsContent value="look" className="min-h-0 flex-1 space-y-5 overflow-y-auto p-4">
          <Field label="Hook kicker (small question)">
            <Input value={project.hook.kicker} placeholder="want to travel on a budget?" onChange={(e) => setHook({ kicker: e.target.value })} />
          </Field>
          <Field label="Hook headline">
            <Textarea rows={2} value={project.hook.text} placeholder={"HOW I LANDED A HOTEL GIG\nIN PUERTO VALLARTA"} onChange={(e) => setHook({ text: e.target.value })} />
          </Field>
          <Field label={`Hook on screen: ${project.hook.dur.toFixed(1)}s`}>
            <Slider min={2} max={7} step={0.5} value={[project.hook.dur]} onValueChange={(v) => setHook({ dur: v[0] })} />
          </Field>
          <Field label="Kicker color">
            <Swatches colors={KICKER_COLORS} value={st.kicker_color} onChange={(c) => setStyle({ kicker_color: c })} />
          </Field>
          <div className="h-px bg-border/60" />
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
          <div className="flex items-center justify-between rounded-xl border border-border p-3">
            <div>
              <div className="text-sm font-medium">Chrome star accents</div>
              <div className="text-xs text-muted-foreground">The emo beach touch, on the hook and step titles</div>
            </div>
            <Switch checked={st.accents} onCheckedChange={(v) => setStyle({ accents: v })} />
          </div>
        </TabsContent>

        <TabsContent value="words" className="min-h-0 flex-1 space-y-3 overflow-y-auto p-4">
          <p className="text-xs text-muted-foreground">Fix words the transcriber mishears. They change in captions everywhere.</p>
          {project.fixes.map(([heard, show], i) => (
            <div key={i} className="flex items-center gap-2">
              <Input value={heard} placeholder="heard" onChange={(e) => update({ fixes: project.fixes.map((f, k) => (k === i ? [e.target.value, f[1]] : f)) })} />
              <span className="text-muted-foreground">→</span>
              <Input value={show} placeholder="show" onChange={(e) => update({ fixes: project.fixes.map((f, k) => (k === i ? [f[0], e.target.value] : f)) })} />
              <button className="text-muted-foreground hover:text-[var(--coral)]" onClick={() => update({ fixes: project.fixes.filter((_, k) => k !== i) })}><Trash2 className="size-4" /></button>
            </div>
          ))}
          <SmoothButton variant="outline" size="sm" onClick={() => update({ fixes: [...project.fixes, ["", ""]] })}><Plus /> Add fix</SmoothButton>
        </TabsContent>

        <TabsContent value="export" className="min-h-0 flex-1 space-y-4 overflow-y-auto p-4">
          <SmoothButton size="lg" className="w-full" loading={!!job} onClick={doExport}><Wand2 /> {job ? "Rendering…" : "Export 9:16 video"}</SmoothButton>
          {job && <div className="space-y-1"><Progress value={job.progress * 100} /><div className="text-xs text-muted-foreground">{job.stage} · {Math.round(job.progress * 100)}%</div></div>}
          {err && <div className="text-sm text-[var(--coral)]">{err}</div>}
          {latest && !job && (
            <div className="space-y-3">
              <VideoAmbient src={api.exportUrl(latest.path)} alt="Latest export" controls className="mx-auto w-[220px]" rounded={20} />
              <div className="text-center text-xs text-muted-foreground">{fmt(latest.duration)} · {latest.cuts} cuts</div>
              <SmoothButton variant="outline" size="sm" className="w-full" onClick={() => api.reveal(latest.path)}><FolderSearch /> Show in Finder</SmoothButton>
            </div>
          )}
          {project.exports.length > 1 && (
            <div className="text-xs text-muted-foreground">{project.exports.length} versions saved in Movies › Cole Curates Studio › exports</div>
          )}
        </TabsContent>
      </Tabs>
    </aside>
  )
}

function Field({ label, children }: { label: string; children: React.ReactNode }) {
  return <div className="space-y-2"><Label className="text-xs uppercase tracking-wide text-muted-foreground">{label}</Label>{children}</div>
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
