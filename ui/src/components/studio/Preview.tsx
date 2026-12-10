import { useEffect, useMemo, useRef, useState } from "react"
import { Pause, Play, RotateCcw } from "lucide-react"
import { api, cardTilt, CARD_DEFAULTS, fmt, isNumberWord, type Card, type Project, type Word } from "@/lib/api"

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

  const { segs, sidOut } = useMemo(() => {
    const byId = new Map(project.sentences.map((s) => [s.id, s]))
    const out: Seg[] = []
    const sidOut = new Map<string, number>()
    let t = 0
    let prevW1 = -10
    for (const sid of project.order) {
      const s = byId.get(sid)
      if (!s?.keep) continue
      const st = Math.max(0, s.start - 0.12), en = s.end + 0.25
      const last = out[out.length - 1]
      if (last && s.w0 === prevW1 + 1) { t += en - last.end; last.end = en; sidOut.set(sid, last.outStart + (s.start - last.start)) }
      else { out.push({ start: st, end: en, sid, outStart: t }); sidOut.set(sid, t + (s.start - st)); t += en - st }
      prevW1 = s.w1
    }
    return { segs: out, sidOut }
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
  const emphasis = useMemo(() => new Set(project.emphasis ?? []), [project.emphasis])
  const { word, pop } = useMemo(() => {
    if (!seg) return { word: "", pop: false }
    let wi = -1
    for (let i = 0; i < words.length; i++) { const x = words[i]; if (x.s <= now && x.s >= seg.start - 0.05) wi = i; if (x.s > now) break }
    const w = words[wi]
    if (!w || now - w.s > 0.9) return { word: "", pop: false }
    let t = w.w.replace(/[.,!?;:]+$/, "")
    for (const [heard, show] of project.fixes) if (heard && heard.toLowerCase().split(" ")[0] === t.toLowerCase()) t = show
    t = st.caption_case === "lower" ? t.toLowerCase() : st.caption_case === "upper" ? t.toUpperCase() : t
    const pop = st.pop !== false && (emphasis.has(wi) || (st.pop_numbers !== false && isNumberWord(t)))
    return { word: t, pop }
  }, [now, words, seg, st.caption_case, st.pop, st.pop_numbers, project.fixes, emphasis])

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

  const liveCards = (project.cards ?? []).flatMap((c) => {
    const t0 = sidOut.get(c.sid)
    if (t0 === undefined) return []
    const s0 = t0 + 0.15, e0 = Math.min(s0 + (c.dur ?? CARD_DEFAULTS.dur), total - 0.05)
    if (outT < s0 || outT > e0) return []
    return [{ c, s0, e0 }]
  })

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
        {liveCards.map(({ c, s0, e0 }) => <PreviewCard key={c.id} card={c} pid={project.id} t={outT} s0={s0} e0={e0} />)}
        {word && (
          <div className="pointer-events-none absolute inset-x-0 -translate-y-1/2 text-center" style={{ top: st.caption_y * K }}>
            <span style={{
              fontFamily: "Inter Cap", fontSize: st.caption_size * K * (pop ? (st.pop_scale ?? 118) / 100 : 1),
              color: pop ? st.pop_color : st.caption_color, textShadow: "0 2px 6px #000b",
            }}>{word}</span>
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

const FRAME_STYLE: Record<string, React.CSSProperties> = {
  white: { background: "#fff", padding: 10 * K },
  seafoam: { background: "#62e8c4", padding: 9 * K },
  chrome: { background: "linear-gradient(180deg,#f6f8fb 0%,#96a0ac 22%,#ecf0f4 45%,#5c6674 62%,#d6dde4 80%,#78828e 100%)", padding: 12 * K },
  none: { padding: 0 },
}

/** Same placement and slide-in as the exported card, scaled to the preview. */
function PreviewCard({ card, pid, t, s0, e0 }: { card: Card; pid: string; t: number; s0: number; e0: number }) {
  const side = card.side ?? CARD_DEFAULTS.side
  const width = (card.width ?? CARD_DEFAULTS.width) * K
  const ease = Math.pow(1 - Math.min(1, Math.max(0, (t - s0) / 0.38)), 3)
  const opacity = Math.min(1, (t - s0) / 0.3, (e0 - t) / 0.3)
  const dx = side === "right" ? 140 * K * ease : side === "left" ? -140 * K * ease : 0
  const dy = side === "center" ? 90 * K * ease : 0
  const left = side === "right" ? PW - 34 * K - width : side === "left" ? 34 * K : (PW - width) / 2
  return (
    <div className="pointer-events-none absolute" style={{
      left, top: (card.y ?? CARD_DEFAULTS.y) * K, width, opacity: Math.max(0, opacity),
      transform: `translate(${dx}px, calc(-50% + ${dy}px)) rotate(${cardTilt(card)}deg)`,
    }}>
      <div style={{ ...FRAME_STYLE[card.frame ?? "white"], borderRadius: 30 * K, boxShadow: "0 10px 24px #0007" }}>
        <img src={api.mediaUrl(pid, card.file)} className="block w-full" style={{ borderRadius: Math.max(8, 30 - 10) * K, maxHeight: 620 * K, objectFit: "cover" }} />
      </div>
    </div>
  )
}
