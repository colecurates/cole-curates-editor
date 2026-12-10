import { useEffect, useMemo, useRef, useState } from "react"
import { Pause, Play, RotateCcw } from "lucide-react"
import { api, fmt, type Project, type Word } from "@/lib/api"

const PW = 380 // preview width in px (output is 1080 wide)
const K = PW / 1080

interface Seg { start: number; end: number; sid: string; outStart: number }

/** Instant preview: plays the kept sentences in story order straight from the working copy,
 *  with captions / hook / labels drawn on top. The exported file uses the same plan with
 *  cut points snapped to silence, so it will be slightly tighter. */
export default function Preview({ project, words }: { project: Project; words: Word[] }) {
  const video = useRef<HTMLVideoElement>(null)
  const [playing, setPlaying] = useState(false)
  const [segIdx, setSegIdx] = useState(0)
  const [now, setNow] = useState(0)
  const segRef = useRef(0)

  const segs = useMemo<Seg[]>(() => {
    const byId = new Map(project.sentences.map((s) => [s.id, s]))
    const out: Seg[] = []
    let t = 0
    let prevW1 = -10
    for (const sid of project.order) {
      const s = byId.get(sid)
      if (!s?.keep) continue
      const st = Math.max(0, s.start - 0.12), en = s.end + 0.25
      const last = out[out.length - 1]
      if (last && s.w0 === prevW1 + 1) { t += en - last.end; last.end = en }
      else { out.push({ start: st, end: en, sid, outStart: t }); t += en - st }
      prevW1 = s.w1
    }
    return out
  }, [project.sentences, project.order])
  const total = segs.length ? segs[segs.length - 1].outStart + (segs[segs.length - 1].end - segs[segs.length - 1].start) : 0

  const restart = () => {
    segRef.current = 0; setSegIdx(0)
    if (video.current && segs[0]) video.current.currentTime = segs[0].start
  }
  useEffect(() => { restart() }, [segs]) // eslint-disable-line react-hooks/exhaustive-deps

  useEffect(() => {
    let raf = 0
    const loop = () => {
      const v = video.current
      if (v && segs.length) {
        const s = segs[segRef.current]
        if (s && v.currentTime >= s.end) {
          const n = segRef.current + 1
          if (n >= segs.length) { v.pause(); setPlaying(false) }
          else { segRef.current = n; setSegIdx(n); v.currentTime = segs[n].start }
        }
        setNow(v.currentTime)
      }
      raf = requestAnimationFrame(loop)
    }
    raf = requestAnimationFrame(loop)
    return () => cancelAnimationFrame(raf)
  }, [segs])

  const seg = segs[segIdx]
  const outT = seg ? seg.outStart + Math.max(0, now - seg.start) : 0
  const st = project.style
  const word = useMemo(() => {
    if (!seg) return ""
    let w: Word | undefined
    for (const x of words) { if (x.s <= now && x.s >= seg.start - 0.05) w = x; if (x.s > now) break }
    if (!w || now - w.s > 0.9) return ""
    let t = w.w.replace(/[.,!?;:]+$/, "")
    for (const [heard, show] of project.fixes) if (heard.toLowerCase().split(" ")[0] === t.toLowerCase()) t = show
    return st.caption_case === "lower" ? t.toLowerCase() : st.caption_case === "upper" ? t.toUpperCase() : t
  }, [now, words, seg, st.caption_case, project.fixes])

  const label = useMemo(() => {
    if (!seg) return null
    const byId = new Map(project.sentences.map((s) => [s.id, s]))
    for (const sg of segs) {
      const s = byId.get(sg.sid)
      if (s?.label) {
        const t0 = sg.outStart
        if (outT >= t0 && outT < t0 + st.label_dur) return s.label
      }
    }
    return null
  }, [outT, segs, seg, project.sentences, st.label_dur])

  const showHook = !!project.hook.text && outT < project.hook.dur

  return (
    <section className="flex min-h-0 flex-col items-center justify-center gap-3 px-6">
      <div className="relative overflow-hidden rounded-[28px] border border-border bg-black shadow-[0_0_80px_-20px_var(--seafoam)]"
        style={{ width: PW, height: PW * 16 / 9 }}>
        <video ref={video} src={api.proxyUrl(project.id)} className="h-full w-full object-cover" playsInline
          onPlay={() => setPlaying(true)} onPause={() => setPlaying(false)} />
        {showHook && (
          <div className="pointer-events-none absolute inset-x-0 text-center" style={{ top: st.hook_y * K }}>
            {project.hook.kicker && (
              <div style={{ fontFamily: "Inter Kicker", fontSize: (st.kicker_size as number ?? 54) * K, color: st.kicker_color, textShadow: "0 2px 6px #0008" }}>
                {project.hook.kicker}
              </div>
            )}
            <div className="whitespace-pre-line leading-[0.95]" style={{ fontFamily: "Bebas Neue", fontSize: st.hook_size * K, color: "#fff", textShadow: "0 3px 8px #000a", letterSpacing: 1 }}>
              {project.hook.text}
            </div>
            {st.accents && <img src="/star4.png" className="absolute animate-pulse" style={{ width: 90 * K, right: 70 * K, top: 30 * K }} />}
          </div>
        )}
        {label && !showHook && (
          <div className="pointer-events-none absolute inset-x-0 text-center" style={{ top: (st.label_y as number ?? 150) * K }}>
            {st.accents && <img src="/star4.png" className="mx-auto" style={{ width: 50 * K, marginBottom: 4 }} />}
            <span style={{ fontFamily: "Inter Cap", fontSize: (st.label_size as number ?? 46) * K, color: "#fff", textShadow: "0 2px 6px #0009" }}>{label}</span>
          </div>
        )}
        {word && (
          <div className="pointer-events-none absolute inset-x-0 -translate-y-1/2 text-center" style={{ top: st.caption_y * K }}>
            <span style={{ fontFamily: "Inter Cap", fontSize: st.caption_size * K, color: st.caption_color, textShadow: "0 2px 6px #000b" }}>{word}</span>
          </div>
        )}
      </div>
      <div className="flex items-center gap-3">
        <button className="rounded-full bg-[var(--seafoam)] p-3 text-black transition hover:scale-105"
          onClick={() => { const v = video.current!; if (v.paused) { if (segRef.current >= segs.length - 1 && now >= (seg?.end ?? 0) - 0.05) restart(); v.play() } else v.pause() }}>
          {playing ? <Pause className="size-5" /> : <Play className="size-5" />}
        </button>
        <button className="rounded-full border border-border p-2.5 text-muted-foreground hover:text-foreground" onClick={restart}><RotateCcw className="size-4" /></button>
        <span className="font-mono text-xs text-muted-foreground">{fmt(outT)} / {fmt(total)}</span>
      </div>
      <p className="max-w-[380px] text-center text-[11px] text-muted-foreground">Live preview. The exported video snaps every cut to the quietest moment, so it plays slightly tighter.</p>
    </section>
  )
}
