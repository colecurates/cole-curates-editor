export type Flag = "retake" | "filler" | "false_start" | "unfinished" | null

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
  skip?: [number, number][]
}

export interface Word { w: string; s: number; e: number; p?: number }

export type CardSide = "right" | "left" | "center"
export type CardFrame = "white" | "chrome" | "seafoam" | "none" | "cutout"
export type CardAnim = "slide" | "pop"
export interface Card {
  id: string
  file: string
  sid: string
  side?: CardSide
  y?: number
  width?: number
  dur?: number
  frame?: CardFrame
  tilt?: number | null
  anim?: CardAnim | null
  motion?: "float" | "still"
  cut?: string | null
  original?: string | null
  w?: number
  h?: number
}
export const CARD_DEFAULTS = { side: "right" as CardSide, y: 560, width: 440, dur: 3.2, frame: "white" as CardFrame }
export const CUTOUT_DEFAULTS = { y: 520, width: 360, frame: "cutout" as CardFrame, anim: "pop" as CardAnim, tilt: 0 }
export const isCutout = (c: Card) => (c.frame ?? CARD_DEFAULTS.frame) === "cutout"
export const cardTilt = (c: Card) => (c.tilt ?? (isCutout(c) ? 0 : ({ right: 3, left: -3, center: 0 } as const)[c.side ?? "right"]))
export const cardAnim = (c: Card): CardAnim => c.anim ?? (isCutout(c) ? "pop" : "slide")

export interface LibItem { id: string; label: string; tags?: string[] }
export interface Library { pack: LibItem[]; mine: LibItem[] }
export interface Clip { src_start: number; src_end: number; sids: string[] }

export interface HookIdea { headline: string; kicker: string; opening_sentence_id: string | null; what_changed: string }
export interface ScriptVersion { hook_line: string; script: string; what_changed: string }
export interface ScriptRun {
  id: string; time: number; script: string; viewer: string; goal: string
  versions: ScriptVersion[]; best: number; on_screen_hook: string; filming_tips: string[]
}
export interface CheckWord { word: string; sure: number; context: string; time: number }
export interface Preset { label: string; [k: string]: unknown }
export type BrandDoc = "about" | "strategy" | "style"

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
  pop: boolean
  pop_color: string
  pop_numbers: boolean
  pop_scale: number
  topic?: string
  topic_size?: number
  topic_y?: number
  topic_color?: string
  preset?: string
  cta_on?: boolean
  cta_follow?: string
  cta_comment?: string
  cta_dur?: number
  [k: string]: unknown
}

export type TitleStyle = "clean" | "mixed" | "flap" | "big"
export interface PostKit { caption: string; hashtags: string[]; comment_prompt: string; follow_line: string; source: "ai" | "template"; note?: string }
export interface BehindStatus { available: boolean; ready: boolean; frames?: number; fps?: number; key?: string; head_y?: number | null; v?: number }

export interface Project {
  id: string
  name: string
  status: "importing" | "ready" | "error"
  error?: string
  duration: number
  sentences: Sentence[]
  order: string[]
  hook: { kicker: string; text: string; dur: number; style?: TitleStyle; behind?: boolean; behind_when?: "start" | "after"; fit_key?: string }
  postkit?: PostKit
  style: Style
  fixes: [string, string][]
  exports: { path: string; time: number; duration: number; cuts: number; cover?: string | null; kit_file?: string; behind?: boolean }[]
  ai_notes?: string
  cards?: Card[]
  card_ideas?: { sid: string; idea: string }[]
  emphasis?: number[]
  checked?: string[]
  settings?: { music?: string | null; music_db?: number; pause_cut?: number }
  hook_lab?: { viewer: string; goal: string; ideas: HookIdea[]; best: number }
  revisions?: { time: number; summary: string; note?: string }[]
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
  hooks: (id: string, viewer: string, goal: string, rounds = 10) =>
    j<Job>(fetch(`/api/projects/${id}/hooks`, json("POST", { viewer, goal, rounds }))),
  revise: (id: string, note: string) => j<Job>(fetch(`/api/projects/${id}/revise`, json("POST", { note }))),
  checkWords: (id: string) => j<CheckWord[]>(fetch(`/api/projects/${id}/check-words`)),
  uploadMedia: (id: string, file: File) =>
    j<{ file: string; w: number; h: number; cutout: boolean; original?: string; library?: LibItem | null }>(
      fetch(`/api/projects/${id}/media?name=${encodeURIComponent(file.name)}`, { method: "PUT", body: file })),
  mediaFromLibrary: (id: string, item: string) =>
    j<{ file: string; w: number; h: number; cutout: boolean }>(fetch(`/api/projects/${id}/media/library`, json("POST", { id: item }))),
  plan: (id: string, sentences?: Sentence[], order?: string[]) =>
    j<Clip[]>(fetch(`/api/projects/${id}/plan`, json("POST", { sentences, order }))),
  library: () => j<Library>(fetch("/api/library")),
  libraryUrl: (item: string) => `/api/library/file?id=${encodeURIComponent(item)}`,
  addToLibrary: (file: File) =>
    j<LibItem>(fetch(`/api/library?name=${encodeURIComponent(file.name)}`, { method: "PUT", body: file })),
  deleteFromLibrary: (item: string) => j<{ ok: boolean }>(fetch(`/api/library?id=${encodeURIComponent(item)}`, { method: "DELETE" })),
  mediaUrl: (id: string, file: string) => `/api/projects/${id}/media/${encodeURIComponent(file)}`,
  brand: () => j<{ docs: Record<BrandDoc, string>; look: Record<string, unknown> | null }>(fetch("/api/brand")),
  saveBrand: (docs: Partial<Record<BrandDoc, string>>) => j<{ docs: Record<BrandDoc, string> }>(fetch("/api/brand", json("PUT", docs))),
  learn: (urls: string[]) => j<Job>(fetch("/api/brand/learn", json("POST", { urls }))),
  presets: () => j<Record<string, Preset>>(fetch("/api/presets")),
  music: () => j<string[]>(fetch("/api/music")),
  uploadMusic: (file: File) =>
    j<{ name: string; all: string[] }>(fetch(`/api/music?name=${encodeURIComponent(file.name)}`, { method: "PUT", body: file })),
  musicUrl: (name: string) => `/api/music/file?name=${encodeURIComponent(name)}`,
  scriptCoach: (script: string, viewer: string, goal: string, rounds = 10) =>
    j<Job>(fetch("/api/script-coach", json("POST", { script, viewer, goal, rounds }))),
  scripts: () => j<ScriptRun[]>(fetch("/api/scripts")),
  health: () => j<{ ok: boolean; ffmpeg: string | null; captions: boolean }>(fetch("/api/health")),
  proxyUrl: (id: string) => `/api/projects/${id}/proxy`,
  thumbUrl: (id: string) => `/api/projects/${id}/thumb`,
  exportUrl: (path: string) => `/api/exports/file?path=${encodeURIComponent(path)}`,
  coverUrl: (path: string) => `/api/exports/cover?path=${encodeURIComponent(path)}`,
  postkit: (id: string) => j<PostKit>(fetch(`/api/projects/${id}/postkit`, json("POST", {}))),
  behind: (id: string) => j<BehindStatus>(fetch(`/api/projects/${id}/behind`)),
  prepareBehind: (id: string) => j<Job>(fetch(`/api/projects/${id}/behind`, json("POST", {}))),
  maskUrl: (id: string, key: string, n: number, v?: number) => `/api/projects/${id}/masks/${key}/m${String(n).padStart(4, "0")}.png${v ? `?v=${v}` : ""}`,
}

export type TripKind = "arrival" | "detail" | "reaction"
export type TripShot = { kind: TripKind; shot: string; tip: string; seconds: number }
export type TripPlace = { name: string; shots: TripShot[]; hooks: string[] }
export type Trip = {
  id: string; name: string; vibe: string; locations: { name: string; note: string }[]
  plan: { locations: TripPlace[]; reminder: string }; source: "claude" | "template"
  checked: Record<string, boolean>; created: number; updated: number
}
export type TripSummary = { id: string; name: string; created: number; places: number; total: number; done: number; source: string }
export type SentTrip = { folder: string; icloud: boolean; files: string[] }

export const tripApi = {
  list: () => j<TripSummary[]>(fetch("/api/trips")),
  get: (id: string) => j<Trip>(fetch(`/api/trips/${id}`)),
  make: (name: string, locations: string[], vibe: string, use_ai: boolean) =>
    j<{ trip: Trip | null; job: Job | null }>(fetch("/api/trips", json("POST", { name, locations, vibe, use_ai }))),
  save: (id: string, patch: Partial<Pick<Trip, "name" | "checked" | "plan">>) => j<Trip>(fetch(`/api/trips/${id}`, json("PUT", patch))),
  remove: (id: string) => j<{ ok: boolean }>(fetch(`/api/trips/${id}`, { method: "DELETE" })),
  text: (id: string) => j<{ text: string }>(fetch(`/api/trips/${id}/text`)),
  cardUrl: (id: string, i: number, v: number | string) => `/api/trips/${id}/card/${i}?v=${v}`,
  send: (id: string) => j<SentTrip>(fetch(`/api/trips/${id}/send`, json("POST", {}))),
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

/** Same rule as the renderer: money, counts and percentages pop on their own. */
export const isNumberWord = (t: string) => /[\d$%€£]|^(hundred|thousand|million|billion|k)$/i.test(t.trim())

export const GOALS = [
  { id: "views", label: "Views" },
  { id: "shares", label: "Shares" },
  { id: "saves", label: "Saves" },
  { id: "follows", label: "Follows" },
  { id: "comments", label: "Comments" },
  { id: "bookings and DMs for Cole Curates", label: "Bookings / DMs" },
]

/** Open the OS file picker and resolve with the chosen file (or null). Works in the app window and browsers. */
export function pickFile(accept: string): Promise<File | null> {
  return new Promise((resolve) => {
    const input = document.createElement("input")
    input.type = "file"
    input.accept = accept
    input.onchange = () => resolve(input.files?.[0] ?? null)
    input.click()
  })
}

export const fmt = (s: number) => `${Math.floor(s / 60)}:${String(Math.floor(s % 60)).padStart(2, "0")}`
