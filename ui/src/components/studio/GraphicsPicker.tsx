import { useEffect, useState } from "react"
import { Loader2, Trash2, Upload, X } from "lucide-react"
import { api, pickFile, type Card, type Library, type LibItem } from "@/lib/api"
import { cn } from "@/lib/utils"

export interface Picked { file: string; w: number; h: number; cutout: boolean; original?: string }

/** Turn what the picker returns into a card: cut-outs pop in with no frame, photos slide in framed. */
export function cardFromPick(sid: string, m: Picked): Card {
  const id = Math.random().toString(36).slice(2, 8)
  const base = { id, sid, file: m.file, w: m.w, h: m.h, original: m.original ?? null }
  return m.cutout ? { ...base, frame: "cutout", cut: m.file } : { ...base, frame: "white" }
}

/** Graphics library: product cut-outs and Studio stickers that pop in beside your head. */
export default function GraphicsPicker({ pid, line, onPick, onClose }: {
  pid: string; line?: string; onPick: (m: Picked) => void; onClose: () => void
}) {
  const [lib, setLib] = useState<Library | null>(null)
  const [tab, setTab] = useState<"mine" | "pack">("mine")
  const [busy, setBusy] = useState<string | null>(null)
  const [err, setErr] = useState<string | null>(null)

  const load = () => api.library().then((l) => { setLib(l); if (!l.mine.length) setTab("pack") }).catch((e) => setErr((e as Error).message))
  useEffect(() => { load() }, []) // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => {
    const k = (e: KeyboardEvent) => { if (e.key === "Escape") onClose() }
    window.addEventListener("keydown", k)
    return () => window.removeEventListener("keydown", k)
  }, [onClose])

  const pick = async (it: LibItem) => {
    setBusy(it.id); setErr(null)
    try { onPick(await api.mediaFromLibrary(pid, it.id)) } catch (e) { setErr((e as Error).message) } finally { setBusy(null) }
  }
  const upload = async () => {
    const f = await pickFile("image/*,.heic,.heif")
    if (!f) return
    setBusy("upload"); setErr(null)
    try { onPick(await api.uploadMedia(pid, f)) } catch (e) { setErr((e as Error).message) } finally { setBusy(null) }
  }
  const remove = async (it: LibItem) => {
    if (!window.confirm(`Remove "${it.label}" from your library? Videos that already use it keep it.`)) return
    await api.deleteFromLibrary(it.id).catch(() => {})
    load()
  }

  const items = (tab === "mine" ? lib?.mine : lib?.pack) ?? []
  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 p-6 backdrop-blur-sm" onClick={onClose}>
      <div className="flex max-h-[85vh] w-full max-w-[720px] flex-col overflow-hidden rounded-2xl border border-border bg-card shadow-2xl" onClick={(e) => e.stopPropagation()}>
        <div className="flex items-start justify-between gap-4 border-b border-border px-5 py-4">
          <div>
            <h2 className="text-base font-semibold">Add a graphic</h2>
            <p className="mt-0.5 text-xs text-muted-foreground">
              {line ? <>It pops in beside you while you say: <span className="italic text-foreground/80">"{line.length > 90 ? line.slice(0, 90) + "…" : line}"</span></> : "It pops in beside you while you say that line."}
            </p>
          </div>
          <button onClick={onClose} className="rounded-md p-1 text-muted-foreground hover:bg-muted hover:text-foreground"><X className="size-4" /></button>
        </div>

        <div className="flex items-center gap-3 px-5 pt-4">
          <button onClick={upload} disabled={!!busy}
            className="flex items-center gap-2 rounded-xl bg-[var(--seafoam)] px-3.5 py-2 text-sm font-medium text-black transition hover:scale-[1.02] disabled:opacity-60">
            {busy === "upload" ? <Loader2 className="size-4 animate-spin" /> : <Upload className="size-4" />}
            {busy === "upload" ? "Cutting it out…" : "Upload a photo"}
          </button>
          <p className="text-[11px] leading-snug text-muted-foreground">
            Snap the real product on a plain table. The background is cut away and it's saved to your cut-outs for next time.
          </p>
        </div>

        <div className="mx-5 mt-4 grid grid-cols-2 gap-1 rounded-lg bg-muted p-1 text-xs">
          {([["mine", `Your cut-outs${lib ? ` (${lib.mine.length})` : ""}`], ["pack", "Studio pack"]] as const).map(([k, l]) => (
            <button key={k} onClick={() => setTab(k)} className={cn("rounded-md py-1.5", tab === k ? "bg-card text-foreground shadow" : "text-muted-foreground")}>{l}</button>
          ))}
        </div>

        {err && <div className="mx-5 mt-3 rounded-lg border border-[var(--coral)]/40 bg-[var(--coral)]/10 px-3 py-2 text-xs text-[var(--coral)]">{err}</div>}

        <div className="min-h-[220px] flex-1 overflow-y-auto p-5">
          {!lib && !err && <div className="flex justify-center py-10 text-muted-foreground"><Loader2 className="size-5 animate-spin" /></div>}
          {lib && items.length === 0 && (
            <div className="py-10 text-center text-sm text-muted-foreground">
              {tab === "mine" ? "No cut-outs yet. Upload a photo of the thing you're talking about." : "The Studio pack is missing. Update the app."}
            </div>
          )}
          <div className="grid grid-cols-4 gap-3">
            {items.map((it) => (
              <div key={it.id} className="group relative">
                <button onClick={() => pick(it)} disabled={!!busy}
                  className="checker flex aspect-square w-full items-center justify-center rounded-xl border border-border p-3 transition hover:border-[var(--seafoam)] hover:shadow-[0_0_24px_-8px_var(--seafoam)] disabled:opacity-60">
                  {busy === it.id ? <Loader2 className="size-5 animate-spin" /> :
                    <img src={api.libraryUrl(it.id)} alt={it.label} loading="lazy" className="max-h-full max-w-full object-contain drop-shadow-[0_4px_6px_rgba(0,0,0,0.5)]" />}
                </button>
                <div className="mt-1 truncate text-center text-[11px] text-muted-foreground">{it.label}</div>
                {tab === "mine" && (
                  <button onClick={() => remove(it)} title="Remove from library"
                    className="absolute right-1.5 top-1.5 rounded-md bg-black/60 p-1 text-white opacity-0 transition hover:text-[var(--coral)] group-hover:opacity-100">
                    <Trash2 className="size-3" />
                  </button>
                )}
              </div>
            ))}
          </div>
        </div>
      </div>
    </div>
  )
}
