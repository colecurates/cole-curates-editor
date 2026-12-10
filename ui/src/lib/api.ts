export type Flag = "retake" | "filler" | "false_start" | null

export interface Sentence {
  id: string
  w0: number
  w1: number
  start: number
  end: number
  text: string
  flag: Flag
  keep: boolean
  label: string | null
  hook?: boolean
}

export interface Word { w: string; s: number; e: number }

export interface Style {
  caption_size: number
  caption_y: number
  caption_case: "lower" | "upper" | "as_said"
  caption_color: string
  hook_size: number
  hook_y: number
  kicker_color: string
  label_dur: number
  accents: boolean
  [k: string]: unknown
}

export interface Project {
  id: string
  name: string
  status: "importing" | "ready" | "error"
  error?: string
  duration: number
  sentences: Sentence[]
  order: string[]
  hook: { kicker: string; text: string; dur: number }
  style: Style
  fixes: [string, string][]
  exports: { path: string; time: number; duration: number; cuts: number }[]
  ai_notes?: string
}

export interface ProjectSummary { id: string; name: string; status: string; duration: number; updated: number }

export interface Job {
  id: string
  kind: string
  project: string
  progress: number
  stage: string
  state: "running" | "done" | "error"
  error: string | null
  result: Record<string, unknown> | null
}

async function j<T>(r: Promise<Response>): Promise<T> {
  const res = await r
  if (!res.ok) {
    let msg = res.statusText
    try { msg = (await res.json()).detail ?? msg } catch { /* ignore */ }
    throw new Error(msg)
  }
  return res.json()
}

const json = (method: string, body: unknown) => ({
  method, headers: { "Content-Type": "application/json" }, body: JSON.stringify(body),
})

export const api = {
  projects: () => j<ProjectSummary[]>(fetch("/api/projects")),
  project: (id: string) => j<Project>(fetch(`/api/projects/${id}`)),
  words: (id: string) => j<Word[]>(fetch(`/api/projects/${id}/words`)),
  importPath: (path: string) => j<{ project: string; job: Job }>(fetch("/api/projects", json("POST", { path }))),
  upload: (file: File) =>
    j<{ project: string; job: Job }>(fetch(`/api/upload?name=${encodeURIComponent(file.name)}`, { method: "PUT", body: file })),
  save: (id: string, patch: Partial<Project>) => j<{ ok: boolean }>(fetch(`/api/projects/${id}`, json("PUT", patch))),
  aiCut: (id: string, target_seconds: number) => j<Job>(fetch(`/api/projects/${id}/ai-cut`, json("POST", { target_seconds }))),
  exportVideo: (id: string) => j<Job>(fetch(`/api/projects/${id}/export`, json("POST", {}))),
  job: (id: string) => j<Job>(fetch(`/api/jobs/${id}`)),
  settings: () => j<{ has_api_key: boolean; api_key_hint: string | null }>(fetch("/api/settings")),
  saveKey: (key: string) => j<{ has_api_key: boolean }>(fetch("/api/settings", json("PUT", { anthropic_api_key: key }))),
  reveal: (path: string) => fetch("/api/reveal", json("POST", { path })),
  proxyUrl: (id: string) => `/api/projects/${id}/proxy`,
  thumbUrl: (id: string) => `/api/projects/${id}/thumb`,
  exportUrl: (path: string) => `/api/exports/file?path=${encodeURIComponent(path)}`,
}

export function pollJob(id: string, onTick: (j: Job) => void): Promise<Job> {
  return new Promise((resolve, reject) => {
    const tick = async () => {
      try {
        const job = await api.job(id)
        onTick(job)
        if (job.state === "done") return resolve(job)
        if (job.state === "error") return reject(new Error(job.error ?? "failed"))
        setTimeout(tick, 700)
      } catch (e) { reject(e) }
    }
    tick()
  })
}

declare global {
  interface Window { pywebview?: { api: { pick_video: () => Promise<string | null> } } }
}

export const fmt = (s: number) => `${Math.floor(s / 60)}:${String(Math.floor(s % 60)).padStart(2, "0")}`
