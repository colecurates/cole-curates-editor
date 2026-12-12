import type { Job } from "@/lib/api"

export type Plat = "tiktok" | "instagram" | "facebook" | "youtube" | "pinterest"
export const PLATS: Plat[] = ["tiktok", "instagram", "facebook", "youtube", "pinterest"]
export const PLAT_LABEL: Record<Plat, string> = {
  tiktok: "TikTok", instagram: "Instagram", facebook: "Facebook", youtube: "YouTube Shorts", pinterest: "Pinterest",
}
export const PLAT_COLOR: Record<Plat, string> = {
  tiktok: "#62e8c4", instagram: "#ff6f61", facebook: "#5b8cff", youtube: "#ff4d4d", pinterest: "#e60023",
}
export const STAGES = ["idea", "filming", "editing", "posted"] as const
export type Stage = typeof STAGES[number]

export interface Task {
  kind: "post" | "stats" | "queue" | "film" | "ideas" | "followers" | "pitch"
  id: string; ref?: string | number; platform?: Plat; video?: string
  title: string; detail: string; urgent?: boolean; done: boolean
}
export interface Insight { kind: string; text: string }
export interface Coach { headline: string; actions: string[]; keep_doing: string; stop_doing: string; time: number }
export interface Totals { views: number; posts: number; median_views: number; engagement: number; save_share: number }
export interface Today {
  tasks: Task[]; week: { posted: number; goal: number }; tip: Insight | null
  upcoming: { id: string; title: string; when: number; platforms: Plat[] }[]
  totals: Totals | Record<string, never>; followers: number; last_coach?: Coach | null
}
export interface Idea {
  id: string; title: string; hook: string; pillar: string; notes: string; stage: Stage; why?: string
  source: string; created: number; project_id?: string
}
export interface PlatPost { caption: string; title?: string; link?: string; status: "draft" | "scheduled" | "posted" | "publishing"; url: string; posted_at: number | null; auto?: boolean; error?: string; media_id?: string; note?: string }
export interface Stats { views?: number; likes?: number; comments?: number; shares?: number; saves?: number; follows?: number; watch_pct?: number; logged_at?: number }
export interface Post {
  id: string; title: string; project_id?: string | null; idea_id?: string | null; video: string; cover?: string | null
  duration?: number | null; pillar: string; hook: string; when: number | null; created: number; copy_source?: string
  source?: "import"; when_posted?: number | null
  platforms: Partial<Record<Plat, PlatPost>>; stats: Partial<Record<Plat, Stats>>
}
export interface Pitch { brand: string; contact: string; status: "to pitch" | "pitched" | "replied" | "booked" | "passed"; follow_up: string; notes: string; amount?: string }
export interface Profile {
  name: string; tagline: string; handles: Record<Plat, string>; followers: Record<Plat, number>
  follower_log: { date: string; platform: Plat; n: number }[]; goal_per_week: number; platforms_on: Plat[]; pillars: string[]
  website: string; email: string; location: string; audience: string; past_brands: string; rates: string; services: string
  pitches: Pitch[]; followers_updated?: number; last_coach?: Coach; tiktok_via?: "metricool" | "tiktok"
}
export interface Insights {
  rows: number; cards: Insight[]; totals: Totals | Record<string, never>
  top: { title: string; platform: Plat; views: number; eng: number; id: string }[]
  platforms: { platform: Plat; posts: number; median_views: number; engagement: number }[]
  pillars: { pillar: string; posts: number; median_views: number; save_share: number }[]
  weekdays: { day: string; posts: number; median_views: number }[]
  followers: { platform: Plat; points: { date: string; n: number }[]; now: number; change_30d: number }[]
}
export interface MetaStatus {
  connected: boolean; app_id: string; has_secret: boolean; page_name?: string; page_id?: string; ig_username?: string | null; ig_id?: string | null
  pages?: { id: string; name: string; ig?: string | null }[]; user_expires?: number; last_sync?: number; scopes: string[]; warning?: string
}
export interface YTStatus { connected: boolean; has_client: boolean; channel_title?: string; channel_id?: string; last_sync?: number; last_upload_private?: boolean }
export const DIRECT: Plat[] = ["instagram", "facebook", "youtube"]
export interface PlatformInfo { label: string; upload: string; api: string }

async function j<T>(r: Promise<Response>): Promise<T> {
  const res = await r
  if (!res.ok) {
    let msg = res.statusText
    try { msg = (await res.json()).detail ?? msg } catch { /* not json */ }
    throw new Error(msg)
  }
  return res.json()
}
const send = (method: string, body: unknown) => ({ method, headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) })

export const social = {
  today: () => j<Today>(fetch("/api/social/today")),
  done: (id: string, done: boolean) => j<unknown>(fetch("/api/social/done", send("POST", { id, done }))),
  platforms: () => j<{ platforms: Record<Plat, PlatformInfo>; order: Plat[] }>(fetch("/api/social/platforms")),
  profile: () => j<Profile>(fetch("/api/social/profile")),
  saveProfile: (patch: Partial<Profile>) => j<Profile>(fetch("/api/social/profile", send("PUT", patch))),
  ideas: () => j<Idea[]>(fetch("/api/social/ideas")),
  addIdea: (idea: Partial<Idea>) => j<Idea>(fetch("/api/social/ideas", send("POST", idea))),
  updateIdea: (id: string, patch: Partial<Idea>) => j<Idea>(fetch(`/api/social/ideas/${id}`, send("PUT", patch))),
  deleteIdea: (id: string) => j<unknown>(fetch(`/api/social/ideas/${id}`, { method: "DELETE" })),
  generateIdeas: (count = 7) => j<Job>(fetch("/api/social/ideas/generate", send("POST", { count }))),
  posts: () => j<Post[]>(fetch("/api/social/posts")),
  newPost: (body: { project_id?: string; video?: string; title?: string; idea_id?: string; platforms?: Plat[]; when?: number | null }) =>
    j<{ post?: Post } & Partial<Job>>(fetch("/api/social/posts", send("POST", body))),
  updatePost: (id: string, patch: Partial<Omit<Post, "platforms">> & { platforms?: Partial<Record<Plat, Partial<PlatPost> | null>> }) =>
    j<Post>(fetch(`/api/social/posts/${id}`, send("PUT", patch))),
  deletePost: (id: string) => j<unknown>(fetch(`/api/social/posts/${id}`, { method: "DELETE" })),
  rewrite: (id: string) => j<Job>(fetch(`/api/social/posts/${id}/rewrite`, send("POST", {}))),
  handoff: (id: string, platform: Plat) => j<{ url: string; video: string }>(fetch(`/api/social/posts/${id}/handoff`, send("POST", { platform }))),
  videoUrl: (id: string) => `/api/social/posts/${id}/video`,
  logStats: (id: string, platform: Plat, stats: Stats) => j<Post>(fetch(`/api/social/posts/${id}/stats`, send("PUT", { platform, ...stats }))),
  importCsv: (file: File, platform: Plat) =>
    j<{ added: number; updated: number; columns: Record<string, string> }>(fetch(`/api/social/import?platform=${platform}`, { method: "PUT", body: file })),
  meta: () => j<MetaStatus>(fetch("/api/connect/meta")),
  connectMeta: (app_id: string, app_secret: string, token: string, page_id?: string) =>
    j<MetaStatus>(fetch("/api/connect/meta", send("POST", { app_id, app_secret, token, page_id }))),
  disconnectMeta: () => j<MetaStatus>(fetch("/api/connect/meta", { method: "DELETE" })),
  syncMeta: () => j<Job>(fetch("/api/connect/meta/sync", send("POST", {}))),
  yt: () => j<YTStatus>(fetch("/api/connect/youtube")),
  ytClient: (json: string) => j<YTStatus>(fetch("/api/connect/youtube/client", send("POST", { json }))),
  ytStart: () => j<{ url: string }>(fetch("/api/connect/youtube/start", send("POST", {}))),
  ytDisconnect: () => j<YTStatus>(fetch("/api/connect/youtube", { method: "DELETE" })),
  ytSync: () => j<Job>(fetch("/api/connect/youtube/sync", send("POST", {}))),
  publish: (id: string, platform: Plat) => j<Job>(fetch(`/api/social/posts/${id}/publish`, send("POST", { platform }))),
  insights: () => j<Insights>(fetch("/api/social/insights")),
  coach: () => j<Job>(fetch("/api/social/coach", send("POST", {}))),
  mediaKit: () => j<{ path: string }>(fetch("/api/social/mediakit", send("POST", {}))),
  pitch: (brand: string, about: string, idea: string) =>
    j<{ pitch?: { subject: string; body: string; source: string } } & Partial<Job>>(fetch("/api/social/pitch", send("POST", { brand, about, idea }))),
}

export const k = (n?: number | null) => {
  const v = Number(n || 0)
  return v >= 1e6 ? `${(v / 1e6).toFixed(1)}M` : v >= 1e4 ? `${(v / 1e3).toFixed(1)}K` : v.toLocaleString()
}
export const pct = (x?: number) => `${((x || 0) * 100).toFixed(1)}%`
export const when = (t: number) => new Date(t * 1000).toLocaleString([], { weekday: "short", month: "short", day: "numeric", hour: "numeric", minute: "2-digit" })

/** datetime-local <input> value <-> unix seconds */
export const toLocalInput = (t: number | null) => {
  if (!t) return ""
  const d = new Date(t * 1000)
  const p = (n: number) => String(n).padStart(2, "0")
  return `${d.getFullYear()}-${p(d.getMonth() + 1)}-${p(d.getDate())}T${p(d.getHours())}:${p(d.getMinutes())}`
}
export const fromLocalInput = (v: string) => (v ? Math.floor(new Date(v).getTime() / 1000) : null)

export async function copyText(t: string) {
  try { await navigator.clipboard.writeText(t); return true } catch {
    const ta = document.createElement("textarea"); ta.value = t; document.body.appendChild(ta); ta.select()
    const ok = document.execCommand("copy"); ta.remove(); return ok
  }
}
