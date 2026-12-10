import { useEffect, useState } from "react"
import { FolderOpen } from "lucide-react"
import AnimatedFileUpload from "@/components/smoothui/animated-file-upload"
import SiriOrb from "@/components/smoothui/siri-orb"
import SmoothButton from "@/components/smoothui/smooth-button"
import { Progress } from "@/components/ui/progress"
import { Input } from "@/components/ui/input"
import { api, fmt, pollJob, type Job, type ProjectSummary } from "@/lib/api"

const ORB = { bg: "#08131f", c1: "#62e8c4", c2: "#ff6f61", c3: "#00aae4" }

export default function Home({ onOpen }: { onOpen: (id: string) => void }) {
  const [projects, setProjects] = useState<ProjectSummary[]>([])
  const [job, setJob] = useState<Job | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [path, setPath] = useState("")
  const native = typeof window !== "undefined" && !!window.pywebview

  useEffect(() => { api.projects().then(setProjects).catch(() => {}) }, [])

  const follow = async (p: Promise<{ project: string; job: Job }>) => {
    setError(null)
    try {
      const { project, job } = await p
      setJob(job)
      await pollJob(job.id, setJob)
      onOpen(project)
    } catch (e) { setError((e as Error).message); setJob(null) }
  }

  const onFiles = (files: File[]) => {
    const f = files[0] as File & { pywebviewFullPath?: string }
    if (!f) return
    follow(f.pywebviewFullPath ? api.importPath(f.pywebviewFullPath) : api.upload(f))
  }

  if (job) {
    return (
      <div className="grid h-full place-items-center">
        <div className="flex w-[420px] flex-col items-center gap-6 text-center">
          <SiriOrb size="180px" state="thinking" colors={ORB} />
          <div>
            <div className="text-xl font-semibold capitalize">{job.stage}…</div>
            <div className="mt-1 text-sm text-muted-foreground">Everything runs on your Mac. A 6 minute 4K clip takes a few minutes.</div>
          </div>
          <Progress value={job.progress * 100} className="w-full" />
        </div>
      </div>
    )
  }

  return (
    <div className="h-full overflow-y-auto"><div className="mx-auto max-w-6xl px-8 py-10">
      <h1 className="font-['Bebas_Neue'] text-5xl tracking-wide">New video</h1>
      <p className="mt-1 text-muted-foreground">Drop a raw clip. I'll transcribe it, flag retakes and dead air, and get it ready to cut.</p>
      <div className="mt-6 grid gap-4 md:grid-cols-[1fr_320px]">
        <AnimatedFileUpload multiple={false} accept="video/*,.mov,.mp4,.m4v" onFilesSelected={onFiles} />
        <div className="flex flex-col justify-center gap-3 rounded-2xl border border-border bg-card/60 p-5">
          {native && (
            <SmoothButton size="lg" onClick={async () => { const p = await window.pywebview!.api.pick_video(); if (p) follow(api.importPath(p)) }}>
              <FolderOpen /> Choose video
            </SmoothButton>
          )}
          <div className="text-xs uppercase tracking-wide text-muted-foreground">or paste a file path</div>
          <div className="flex gap-2">
            <Input value={path} onChange={(e) => setPath(e.target.value)} placeholder="~/Movies/IMG_6239.MOV" />
            <SmoothButton variant="outline" disabled={!path} onClick={() => follow(api.importPath(path))}>Go</SmoothButton>
          </div>
          {error && <div className="text-sm text-[var(--coral)]">{error}</div>}
        </div>
      </div>

      <h2 className="mt-12 font-['Bebas_Neue'] text-3xl tracking-wide">Your projects</h2>
      {projects.length === 0 && <p className="mt-2 text-sm text-muted-foreground">Nothing yet. Your first edit will show up here.</p>}
      <div className="mt-4 grid grid-cols-2 gap-4 sm:grid-cols-3 lg:grid-cols-5">
        {projects.map((p) => (
          <button key={p.id} onClick={() => p.status === "ready" && onOpen(p.id)}
            className="group overflow-hidden rounded-2xl border border-border bg-card text-left transition hover:-translate-y-0.5 hover:border-[var(--seafoam)]">
            <div className="aspect-[9/16] overflow-hidden bg-muted">
              {p.status === "ready" && <img src={api.thumbUrl(p.id)} className="h-full w-full object-cover transition group-hover:scale-105" />}
            </div>
            <div className="p-3">
              <div className="truncate text-sm font-medium">{p.name}</div>
              <div className="text-xs text-muted-foreground">{p.status === "ready" ? fmt(p.duration || 0) + " raw" : p.status}</div>
            </div>
          </button>
        ))}
      </div>
    </div></div>
  )
}
