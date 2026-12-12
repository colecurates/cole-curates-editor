import { useEffect, useMemo, useRef, useState } from "react"
import { Pause, Play, RotateCcw } from "lucide-react"
import { api, cardAnim, cardTilt, CARD_DEFAULTS, CUTOUT_DEFAULTS, fmt, isCutout, isNumberWord, type BehindStatus, type Card, type Clip, type Project, type Word } from "@/lib/api"
import TitleOverlay, { fpx, behindStart, BEHIND_FADE } from "./Titles"

const PW = 380 // preview width in px (output is 1080 wide)
const K = PW / 1080

interface Seg { start: number; end: number; sids: string[]; outStart: number }

/** Preview plays exactly the clips the export will cut (the server works out the cut points from the
 *  audio: sentence edges land in the silence, restarts and half-finished sentences are left out),
 *  with captions / hook / labels / graphics drawn on top. */
export default function Preview({ project, words }: { project: Project; words: Word[] }) {
  // Two copies of the working video take turns: while one plays a clip, the other is already parked at the
  // start of the next clip, so every cut is instant (one video seeking at each cut makes a little hitch).
  const vidA = useRef<HTMLVideoElement>(null)
  const vidB = useRef<HTMLVideoElement>(null)
  const vids = [vidA, vidB]
  const actRef = useRef(0)
  const [act, setAct] = useState(0)
  const unlocked = useRef(false)
  const [playing, setPlaying] = useState(false)
  const [segIdx, setSegIdx] = useState(0)
  const [now, setNow] = useState(0)
  const segRef = useRef(0)

  const [clips, setClips] = useState<Clip[]>([])
  const clipKey = useRef("")
  useEffect(() => {
    let alive = true
    const t = setTimeout(() => {
      api.plan(project.id, project.sentences, project.order).then((c) => {
        const k = JSON.stringify(c)
        if (alive && k !== clipKey.current) { clipKey.current = k; setClips(c) }
      }).catch(() => { /* keep the last plan */ })
    }, 250)
    return () => { alive = false; clearTimeout(t) }
  }, [project.id, project.sentences, project.order])

  const { segs, sidOut } = useMemo(() => {
    const byId = new Map(project.sentences.map((s) => [s.id, s]))
    const out: Seg[] = []
    const sidOut = new Map<string, number>()
    let t = 0
    for (const c of clips) {
      out.push({ start: c.src_start, end: c.src_end, sids: c.sids, outStart: t })
      for (const sid of c.sids) {
        const s = byId.get(sid)
        if (s && !sidOut.has(sid)) sidOut.set(sid, t + Math.max(0, s.start - c.src_start))
      }
      t += c.src_end - c.src_start
    }
    return { segs: out, sidOut }
  }, [clips]) // eslint-disable-line react-hooks/exhaustive-deps
  const total = segs.length ? segs[segs.length - 1].outStart + (segs[segs.length - 1].end - segs[segs.length - 1].start) : 0

  const park = (vi: number, n: number) => {
    const v = vids[vi].current, sg = segs[n]
    if (v && sg) { v.pause(); v.currentTime = sg.start }
  }
  const restart = () => {
    segRef.current = 0; setSegIdx(0); actRef.current = 0; setAct(0)
    park(0, 0); park(1, 1)
  }
  useEffect(() => { restart() }, [segs]) // eslint-disable-line react-hooks/exhaustive-deps

  useEffect(() => {
    let raf = 0
    const loop = () => {
      const v = vids[actRef.current].current
      if (v && segs.length) {
        const sg = segs[segRef.current]
        if (sg && !v.paused && v.currentTime >= sg.end - 0.015) {
          const n = segRef.current + 1
          if (n >= segs.length) { v.pause(); setPlaying(false) }
          else {
            const other = 1 - actRef.current
            const w = vids[other].current
            segRef.current = n; setSegIdx(n)
            if (w && Math.abs(w.currentTime - segs[n].start) < 0.25) {
              w.play().catch(() => { v.currentTime = segs[n].start; v.play() })
              v.pause()
              actRef.current = other; setAct(other)
              if (segs[n + 1]) v.currentTime = segs[n + 1].start     // park the old one at the clip after next
            } else {
              v.currentTime = segs[n].start                           // not parked yet: plain seek
              if (w && segs[n + 1]) w.currentTime = segs[n + 1].start
            }
          }
        }
        setNow(vids[actRef.current].current?.currentTime ?? 0)
      }
      raf = requestAnimationFrame(loop)
    }
    raf = requestAnimationFrame(loop)
    return () => cancelAnimationFrame(raf)
  }, [segs]) // eslint-disable-line react-hooks/exhaustive-deps

  const togglePlay = () => {
    const v = vids[actRef.current].current, w = vids[1 - actRef.current].current
    if (!v) return
    if (!playing) {
      if (segRef.current >= segs.length - 1 && now >= (segs[segRef.current]?.end ?? 0) - 0.05) restart()
      const cur = vids[actRef.current].current!
      if (w && !unlocked.current) {
        // WebKit only lets a video play on its own after it has played once from a click: do it silently now
        const t = w.currentTime
        w.muted = true
        w.play().then(() => { w.pause(); w.muted = false; w.currentTime = t }).catch(() => { w.muted = false })
        unlocked.current = true
      }
      cur.play(); setPlaying(true)
    } else {
      v.pause(); setPlaying(false)
    }
  }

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
    const pop = !!st.pop && (emphasis.has(wi) || (!!st.pop_numbers && isNumberWord(t)))
    return { word: t, pop }
  }, [now, words, seg, st.caption_case, st.pop, st.pop_numbers, project.fixes, emphasis])

  const label = useMemo(() => {
    const byId = new Map(project.sentences.map((s) => [s.id, s]))
    for (const [sid, t0] of sidOut) {
      const lab = byId.get(sid)?.label
      if (lab && outT >= t0 && outT < t0 + st.label_dur) return lab
    }
    return null
  }, [outT, sidOut, project.sentences, st.label_dur])

  const showHook = !!project.hook.text && outT < project.hook.dur

  const liveCards = (project.cards ?? []).flatMap((c) => {
    const t0 = sidOut.get(c.sid)
    if (t0 === undefined) return []
    const s0 = t0 + 0.15, e0 = Math.min(s0 + (c.dur ?? CARD_DEFAULTS.dur), total - 0.05)
    if (outT < s0 || outT > e0) return []
    return [{ c, s0, e0 }]
  })

  // "text behind me": person masks for the title window (made on the Mac), drawn over the title on a canvas
  const behindOn = !!project.hook.behind && !!project.hook.text
  const [behind, setBehind] = useState<BehindStatus | null>(null)
  const [prep, setPrep] = useState<number | null>(null)
  const [maskTick, setMaskTick] = useState(0)
  const masks = useRef<HTMLImageElement[]>([])
  const canvasRef = useRef<HTMLCanvasElement>(null)
  const preparing = useRef(false)
  useEffect(() => {
    if (!behindOn) return
    let alive = true
    const check = async (tries: number): Promise<void> => {
      const b = await api.behind(project.id).catch(() => null)
      if (!alive || !b) return
      setBehind(b)
      if (b.ready && b.key && b.frames) {
        let got = 0
        setMaskTick(0)
        masks.current = Array.from({ length: b.frames }, (_, i) => {
          const im = new Image()
          // redraw when masks arrive: while paused nothing else re-renders, so the cut-out would stay empty
          im.onload = () => { got++; if (alive && (i === 0 || got === b.frames || got % 15 === 0)) setMaskTick((n) => n + 1) }
          im.src = api.maskUrl(project.id, b.key!, i + 1, b.v)
          return im
        })
      } else if (b.available && !preparing.current && tries > 0) {
        preparing.current = true
        const j = await api.prepareBehind(project.id).catch(() => null)
        if (j) { for (let n = 0; n < 120 && alive; n++) { await new Promise((r) => setTimeout(r, 1000)); const s = await api.job(j.id).catch(() => null); if (!s || s.state !== "running") break; setPrep(s.progress ?? 0) } }
        setPrep(null)
        preparing.current = false
        if (alive) return check(tries - 1)
      }
    }
    const t = setTimeout(() => { check(1) }, 1200)   // wait for the cut and the saved project to settle
    return () => { alive = false; clearTimeout(t) }
  }, [behindOn, project.id, project.hook.dur, clips]) // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => {
    const cv = canvasRef.current, v = vids[actRef.current].current
    if (!cv || !v || !behind?.ready || !masks.current.length || !showHook || v.readyState < 2) return
    const dpr = window.devicePixelRatio || 1
    const w = Math.round(PW * dpr), h = Math.round(PW * 16 / 9 * dpr)
    if (cv.width !== w) { cv.width = w; cv.height = h }
    const c = cv.getContext("2d")
    const m = masks.current[Math.min(masks.current.length - 1, Math.floor(outT * (behind.fps ?? 30)))]
    if (!c || !m?.complete || !m.naturalWidth) return
    c.globalCompositeOperation = "source-over"
    c.clearRect(0, 0, w, h)
    const fadeIn = Math.min(1, Math.max(0, (titleT - behindStart(project.hook, st)) / BEHIND_FADE))
    if (fadeIn <= 0) return
    c.globalAlpha = fadeIn
    c.drawImage(v, 0, 0, w, h)
    c.globalAlpha = 1
    c.globalCompositeOperation = "destination-in"
    c.drawImage(m, 0, 0, w, h)
  })

  // the title drawn in two parts (under / over Cole) once her cut-outs are ready
  // also redraw once a paused video has its frame ready (first load, or after a seek)
  useEffect(() => {
    const els = [vidA.current, vidB.current].filter(Boolean) as HTMLVideoElement[]
    const bump = () => setMaskTick((n) => (n > 0 ? n + 1 : n))
    els.forEach((el) => { el.addEventListener("loadeddata", bump); el.addEventListener("seeked", bump) })
    return () => els.forEach((el) => { el.removeEventListener("loadeddata", bump); el.removeEventListener("seeked", bump) })
  }, []) // eslint-disable-line react-hooks/exhaustive-deps
  const layered = behindOn && !!behind?.ready && maskTick > 0 && !!masks.current[0]?.complete
  // paused at the very start: show the finished title instead of an empty frame
  const titleT = !playing && outT === 0 ? Math.min(project.hook.dur - 0.3, 2.4) : outT

  // end-of-video buttons
  const ctaDur = Number(st.cta_dur ?? 3.4)
  const [followY, commentY] = ctaYs(st.caption_y)
  const ctas = !st.cta_on || total < 6 ? [] : ([
    st.cta_follow?.trim() ? { kind: "follow" as const, text: st.cta_follow.trim(), s0: total - 0.12 - ctaDur, e0: total - 0.12, y: followY } : null,
    st.cta_comment?.trim() ? { kind: "comment" as const, text: st.cta_comment.trim(), s0: total - 0.12 - ctaDur + 0.6, e0: total - 0.12, y: commentY } : null,
  ].filter(Boolean) as { kind: "follow" | "comment"; text: string; s0: number; e0: number; y: number }[])

  return (
    <section className="flex min-h-0 flex-col items-center justify-center gap-4 px-8">
      <div className="relative overflow-hidden rounded-[28px] border border-border bg-black shadow-[0_0_80px_-20px_var(--seafoam)]"
        style={{ width: PW, height: PW * 16 / 9 }}>
        {[vidA, vidB].map((r, i) => (
          <video key={i} ref={r} src={api.proxyUrl(project.id)} preload="auto" playsInline
            className="absolute inset-0 h-full w-full object-cover" style={{ opacity: act === i ? 1 : 0 }} />
        ))}
        {!!st.topic && !showHook && (
          <div className="pointer-events-none absolute inset-x-0 text-center" style={{ top: ((st.topic_y as number) ?? 230) * K }}>
            <span style={{ fontFamily: (st.topic_font as string) ?? "TikTok Sans SemiBold", fontSize: fpx((st.topic_font as string) ?? "TikTok Sans SemiBold", (st.topic_size as number) ?? 58, K), color: (st.topic_color as string) ?? "#fff", textShadow: "0 2px 5px #0007" }}>{st.topic}</span>
          </div>
        )}
        {showHook && <TitleOverlay hook={project.hook} st={st} t={titleT} k={K} part={layered ? "back" : "all"} />}
        {showHook && behindOn && <canvas ref={canvasRef} className="pointer-events-none absolute inset-0 h-full w-full" />}
        {showHook && layered && <TitleOverlay hook={project.hook} st={st} t={titleT} k={K} part="front" />}
        {showHook && st.accents && <img src={`/accent-${(st.accent_sticker as string) ?? "star4"}.png`} className="pointer-events-none absolute animate-pulse" style={{ width: 90 * K, right: 70 * K, top: (st.hook_y + 30) * K }} />}
        {label && !showHook && (
          <div className="pointer-events-none absolute inset-x-0 text-center" style={{ top: (st.label_y as number ?? 150) * K }}>
            {st.accents && <img src={`/accent-${(st.accent_sticker as string) ?? "star4"}.png`} className="mx-auto" style={{ width: 50 * K, marginBottom: 4 }} />}
            <span style={{ fontFamily: (st.caption_font as string) ?? "TikTok Sans SemiBold", fontSize: fpx((st.caption_font as string) ?? "TikTok Sans SemiBold", (st.label_size as number) ?? 46, K), color: "#fff", textShadow: "0 2px 5px #0007" }}>{label}</span>
          </div>
        )}
        {liveCards.map(({ c, s0, e0 }) => <PreviewCard key={c.id} card={c} pid={project.id} t={outT} s0={s0} e0={e0} />)}
        {word && (
          <div className="pointer-events-none absolute inset-x-0 -translate-y-1/2 text-center" style={{ top: st.caption_y * K }}>
            <span style={{
              fontFamily: (st.caption_font as string) ?? "TikTok Sans SemiBold", fontSize: fpx((st.caption_font as string) ?? "TikTok Sans SemiBold", st.caption_size, K) * (pop ? (st.pop_scale ?? 118) / 100 : 1),
              color: pop ? st.pop_color : st.caption_color, textShadow: "0 2px 5px #0007",
              letterSpacing: Number(st.caption_spacing ?? 0) * K,
            }}>{word}</span>
          </div>
        )}
        {ctas.map((c) => <PreviewCta key={c.kind} {...c} t={outT} />)}
        {behindOn && !behind?.ready && !!project.hook.text && (
          <div className="pointer-events-none absolute left-3 top-3 rounded-full bg-black/60 px-2.5 py-1 text-[10px] text-white/90">
            {behind && !behind.available ? "text behind you works in the Mac app" : `finding you for the title… ${prep != null ? Math.round(prep * 100) + "%" : ""}`}
          </div>
        )}
      </div>
      <div className="flex items-center gap-3">
        <button className="rounded-full bg-[var(--seafoam)] p-3 text-black transition hover:scale-105"
          onClick={togglePlay}>
          {playing ? <Pause className="size-5" /> : <Play className="size-5" />}
        </button>
        <button className="rounded-full border border-border p-2.5 text-muted-foreground hover:text-foreground" onClick={restart}><RotateCcw className="size-4" /></button>
        <span className="font-mono text-xs text-muted-foreground">{fmt(outT)} / {fmt(total)}</span>
      </div>
      <p className="max-w-[380px] text-center text-[11px] text-muted-foreground">Live preview: plays exactly the cuts your export will have.</p>
    </section>
  )
}

const FRAME_STYLE: Record<string, React.CSSProperties> = {
  white: { background: "#fff", padding: 10 * K },
  seafoam: { background: "#62e8c4", padding: 9 * K },
  chrome: { background: "linear-gradient(180deg,#f6f8fb 0%,#96a0ac 22%,#ecf0f4 45%,#5c6674 62%,#d6dde4 80%,#78828e 100%)", padding: 12 * K },
  none: { padding: 0 },
}

/** Same placement and animation as the exported card, scaled to the preview. */
function PreviewCard({ card, pid, t, s0, e0 }: { card: Card; pid: string; t: number; s0: number; e0: number }) {
  const cut = isCutout(card)
  const side = card.side ?? CARD_DEFAULTS.side
  const size = (card.width ?? (cut ? CUTOUT_DEFAULTS.width : CARD_DEFAULTS.width)) * K
  // cut-outs: size is the longest side (same as the export)
  const width = cut && card.w && card.h && card.h > card.w ? size * (card.w / card.h) : size
  const left = side === "right" ? PW - 34 * K - width : side === "left" ? 34 * K : (PW - width) / 2
  const top = (card.y ?? (cut ? CUTOUT_DEFAULTS.y : CARD_DEFAULTS.y)) * K
  let transform: string, opacity: number
  if (cardAnim(card) === "pop") {
    // ease-out-back scale from 45% with a tiny bob, fade out at the end (matches the export)
    const u = Math.min(1, Math.max(0, (t - s0) / 0.24))
    const back = 1 + 2.70158 * Math.pow(u - 1, 3) + 1.70158 * Math.pow(u - 1, 2)
    const sc = 0.45 + 0.55 * back
    const still = card.motion === "still"
    const bob = still ? 4 * K * Math.sin(t * 1.8) : 9 * K * Math.sin((2 * Math.PI * (t - s0)) / 2.2)
    const sway = still ? 0 : 2.86 * Math.sin((2 * Math.PI * (t - s0)) / 2.8)
    transform = `translate(0, calc(-50% + ${bob}px)) scale(${sc}) rotate(${cardTilt(card) + sway}deg)`
    opacity = Math.min(1, (e0 - t) / 0.2)
  } else {
    const ease = Math.pow(1 - Math.min(1, Math.max(0, (t - s0) / 0.38)), 3)
    const dx = side === "right" ? 140 * K * ease : side === "left" ? -140 * K * ease : 0
    const dy = side === "center" ? 90 * K * ease : 0
    transform = `translate(${dx}px, calc(-50% + ${dy}px)) rotate(${cardTilt(card)}deg)`
    opacity = Math.min(1, (t - s0) / 0.3, (e0 - t) / 0.3)
  }
  return (
    <div className="pointer-events-none absolute" style={{ left, top, width, opacity: Math.max(0, opacity), transform, transformOrigin: "center" }}>
      {cut ? (
        <img src={api.mediaUrl(pid, card.file)} className="block w-full" style={{ maxHeight: 620 * K, objectFit: "contain", filter: "drop-shadow(0 4px 6px #0008)" }} />
      ) : (
        <div style={{ ...FRAME_STYLE[card.frame ?? "white"], borderRadius: 30 * K, boxShadow: "0 10px 24px #0007" }}>
          <img src={api.mediaUrl(pid, card.file)} className="block w-full" style={{ borderRadius: Math.max(8, 30 - 10) * K, maxHeight: 620 * K, objectFit: "cover" }} />
        </div>
      )}
    </div>
  )
}

/** The follow pill and comment bubble, drawn like the exported ones (engine/cta.py), same pop and float. */
// below the caption line, or above it when captions sit low (mirrors engine/cta.py positions())
function ctaYs(captionY: number): [number, number] {
  if (captionY <= 1150) { const fy = Math.max(1270, captionY + 200); return [fy, fy + 160] }
  return [captionY - 360, captionY - 200]
}

function PreviewCta({ kind, text, s0, e0, y, t }: { kind: "follow" | "comment"; text: string; s0: number; e0: number; y: number; t: number }) {
  if (t < s0 || t > e0) return null
  const u = Math.min(1, Math.max(0, (t - s0) / 0.24))
  const sc = 0.45 + 0.55 * (1 + 2.70158 * Math.pow(u - 1, 3) + 1.70158 * Math.pow(u - 1, 2))
  const bob = 9 * K * Math.sin((2 * Math.PI * (t - s0)) / 2.2)
  const sway = 2.86 * Math.sin((2 * Math.PI * (t - s0)) / 2.8)
  const op = Math.min(1, (e0 - t) / 0.2)
  const box: React.CSSProperties = {
    position: "absolute", left: "50%", top: y * K, transform: `translate(-50%, calc(-50% + ${bob}px)) scale(${sc}) rotate(${sway}deg)`,
    opacity: Math.max(0, op), background: "#fff", color: "#111418", boxShadow: "0 10px 14px #0006", whiteSpace: kind === "follow" ? "nowrap" : "normal",
  }
  if (kind === "follow") {
    return (
      <div className="pointer-events-none flex items-center" style={{ ...box, height: 104 * K, borderRadius: 52 * K, padding: `0 ${40 * K}px 0 ${14 * K}px`, gap: 22 * K }}>
        <span className="flex items-center justify-center rounded-full" style={{ width: 76 * K, height: 76 * K, background: "#FF6F61", color: "#fff", fontSize: 54 * K, lineHeight: 1, fontWeight: 700 }}>+</span>
        <span style={{ fontFamily: "TikTok Sans Bold", fontSize: 44 * K }}>{text}</span>
      </div>
    )
  }
  return (
    <div className="pointer-events-none flex items-center" style={{ ...box, width: "max-content", maxWidth: (26 + 64 + 22 + 640 + 34) * K, borderRadius: 34 * K, padding: `${20 * K}px ${34 * K}px ${20 * K}px ${26 * K}px`, gap: 22 * K }}>
      <span className="absolute" style={{ left: 46 * K, bottom: -20 * K, width: 0, height: 0, borderLeft: `${6 * K}px solid transparent`, borderRight: `${38 * K}px solid transparent`, borderTop: `${22 * K}px solid #fff` }} />
      <span className="flex shrink-0 items-center justify-center rounded-full" style={{ width: 64 * K, height: 64 * K, background: "#62E8C4" }}>
        <span style={{ width: 40 * K, height: 26 * K, borderRadius: 9 * K, background: "#fff", display: "block" }} />
      </span>
      <span style={{ fontFamily: "TikTok Sans SemiBold", fontSize: 40 * K, lineHeight: 1.3 }}>{text}</span>
    </div>
  )
}
