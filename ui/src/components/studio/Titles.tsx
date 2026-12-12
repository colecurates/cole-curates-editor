/** Preview of the on-screen title, mirroring engine/titles.py: same layout rules, same sizes
 *  (libass draws text at Fontsize / R pixels per em, so CSS sizes divide by the same R) and the same
 *  deterministic split-flap sequence, so the preview matches the export. */
import type { Project, Style } from "@/lib/api"

const W = 1080
const FONT_R: Record<string, number> = {
  "Instrument Serif": 1.285, Pacifico: 1.943, "Bebas Neue": 1.2, "Pinyon Script": 1.553,
  "Imperial Script": 1.383, "Montserrat ExtraBold": 1.573, "DynaPuff Bold": 1.27,
}
export const fontR = (name: string) => FONT_R[name] ?? 1.37
/** CSS px for a libass Fontsize in a preview scaled by k */
export const fpx = (font: string, size: number, k: number) => (size / fontR(font)) * k

/* ---------- text measuring (canvas, same fonts as the export) ---------- */
let ctx: CanvasRenderingContext2D | null = null
function measure(text: string, font: string, fs: number, italic = false) {
  if (!ctx) ctx = document.createElement("canvas").getContext("2d")
  const em = fs / fontR(font)
  if (!ctx) return text.length * em * 0.55
  ctx.font = `${italic ? "italic " : ""}${em}px "${font}"`
  return ctx.measureText(text).width
}
const plain = (t: string) => (t || "").replace(/\*/g, "")

function wrapLines(text: string, font: string, fs: number, maxW = W - 140) {
  const out: string[] = []
  for (const para of plain(text).split("\n")) {
    let lines: string[] = [], cur = ""
    for (const w of para.split(/\s+/).filter(Boolean)) {
      const trial = (cur + " " + w).trim()
      if (cur && measure(trial, font, fs) > maxW) { lines.push(cur); cur = w } else cur = trial
    }
    if (cur) lines.push(cur)
    if (lines.length === 2 && lines[1].split(" ").length === 1 && lines[0].split(" ").length > 2) {
      const a = lines[0].split(" ")
      lines = [a.slice(0, -1).join(" "), a[a.length - 1] + " " + lines[1]]
    }
    out.push(...lines)
  }
  return out
}

/* ---------- mixed fonts ---------- */
type Role = "base" | "serif" | "script"
const MIX: Record<Role, [string, number]> = { base: ["TikTok Sans Black", 1.0], serif: ["Instrument Serif", 1.3], script: ["Pacifico", 1.02] }
const MIX_SCALE = 1.18
const MIX_SCRIPTS: Record<string, number> = { Pacifico: 1.02, "Pinyon Script": 1.42, "Imperial Script": 1.34 }
const STOP = new Set("a an and the of to in on at for with my your our i me you we it is was be are so how what why this that from got get just like by or as up out off all".split(" "))
const SERIF_FIRST = /^(free|budget|cheap|best|secret|never|only|hack|hacks|broke|paid|zero|first|real|\$?\d[\d,.]*k?%?|\$\S+)$/i

export function mixedRoles(text: string): [string, Role][] {
  const raw = (text || "").replace(/\n/g, " ")
  if (raw.includes("*")) {
    const out: [string, Role][] = []
    let k = 0
    raw.split("*").forEach((part, i) => {
      const ws = part.split(/\s+/).filter(Boolean)
      if (i % 2 && ws.length) { const role: Role = k % 2 ? "script" : "serif"; k++; ws.forEach((w) => out.push([w, role])) }
      else ws.forEach((w) => out.push([w, "base"]))
    })
    return out
  }
  const words = raw.split(/\s+/).filter(Boolean)
  const core = words.map((w) => w.replace(/[^\w$%']/g, "").toLowerCase())
  const roles: Role[] = words.map(() => "base")
  const content = core.map((c, i) => [c, i] as const).filter(([c]) => c && !STOP.has(c) && c.length >= 3).map(([, i]) => i)
  if (content.length) {
    const j = content[content.length - 1]
    roles[j] = "script"
    let k = j - 1
    while (k >= 0 && /^[A-Z]/.test(words[k]) && /^[A-Z]/.test(words[j]) && !STOP.has(core[k])) { roles[k] = "script"; k-- }
  }
  let pick = content.filter((i) => roles[i] === "base" && SERIF_FIRST.test(core[i]))
  if (!pick.length) pick = content.filter((i) => roles[i] === "base" && i > 0).sort((a, b) => core[b].length - core[a].length).slice(0, 1)
  pick.slice(0, 1).forEach((i) => { roles[i] = "serif" })
  return words.map((w, i) => [w, roles[i]])
}

interface MixWord { w: string; font: string; fs: number; role: Role }
function mixedLayout(text: string, hs: number, script = "Pacifico", maxW = W - 120): MixWord[][] {
  const baseEm = (hs * MIX_SCALE) / fontR("TikTok Sans Black")
  const items: MixWord[] = mixedRoles(text).map(([w, role]) => {
    let [font, k] = MIX[role]
    if (role === "script" && MIX_SCRIPTS[script]) { font = script; k = MIX_SCRIPTS[script] }
    return { w, font, fs: Math.round(baseEm * k * fontR(font)), role }
  })
  const lines: MixWord[][] = []
  let cur: MixWord[] = [], cw = 0
  const sp = measure(" ", "TikTok Sans Black", hs * MIX_SCALE)
  for (const it of items) {
    const ww = measure(it.w, it.font, it.fs, it.role === "serif")
    if (cur.length && cw + sp + ww > maxW) { lines.push(cur); cur = []; cw = 0 }
    cw += (cur.length ? sp : 0) + ww
    cur.push(it)
  }
  if (cur.length) lines.push(cur)
  return lines
}
const lineH = (line: MixWord[]) => Math.max(...line.map((x) => x.fs / fontR(x.font))) * 1.08

/* ---------- split-flap ---------- */
const FLAP_CHARS = "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789"
const FLAP_STEP = 0.07
const FLAP_MAXC = 16
function h32(x: number) {
  x = x >>> 0
  x = ((x ^ 61) ^ (x >>> 16)) >>> 0
  x = Math.imul(x, 9) >>> 0
  x = (x ^ (x >>> 4)) >>> 0
  x = Math.imul(x, 0x27d4eb2d) >>> 0
  x = (x ^ (x >>> 15)) >>> 0
  return x
}
function flapLines(text: string) {
  const lines: string[] = []
  let cur = ""
  for (let w of plain(text).toUpperCase().split(/\s+/).filter(Boolean)) {
    while (w.length > FLAP_MAXC) { if (cur) { lines.push(cur); cur = "" } lines.push(w.slice(0, FLAP_MAXC)); w = w.slice(FLAP_MAXC) }
    if (cur && cur.length + 1 + w.length > FLAP_MAXC) { lines.push(cur); cur = w } else cur = (cur + " " + w).trim()
  }
  if (cur) lines.push(cur)
  return lines.slice(0, 4)
}
interface Tile { x: number; y: number; w: number; h: number; ch: string; t0: number; land: number; i: number }
function flapBoard(text: string, top: number): Tile[] {
  const lines = flapLines(text)
  if (!lines.length) return []
  const ncol = Math.max(...lines.map((l) => l.length))
  const gap = 6
  const tw = Math.min(84, (W - 120 - gap * (ncol - 1)) / ncol)
  const th = Math.round(tw * 1.42)
  const x0 = (W - (ncol * tw + (ncol - 1) * gap)) / 2
  const tiles: Tile[] = []
  let i = 0
  lines.forEach((line, r) => {
    const pad = Math.floor((ncol - line.length) / 2)
    const row = " ".repeat(pad) + line + " ".repeat(ncol - line.length - pad)
    for (let c = 0; c < row.length; c++) {
      const land = 0.35 + 0.05 * c + 0.12 * r + ((h32(i * 31 + 7) % 1000) / 1000) * 0.3
      tiles.push({ x: x0 + c * (tw + gap), y: top + r * (th + gap), w: tw, h: th, ch: row[c], t0: 0.03 * c + 0.05 * r, land, i })
      i++
    }
  })
  return tiles
}
function flapChar(i: number, t: number, land: number, ch: string) {
  if (ch === " " || t >= land) return ch
  const k = Math.floor(t / FLAP_STEP)
  return FLAP_CHARS[h32(i * 7919 + k * 104729 + 1) % FLAP_CHARS.length]
}

/* ---------- big word (made for "title behind me") ---------- */
const BIG_FONT = "TikTok Sans Black", LEAD_FONT = "TikTok Sans Bold"
const BIG_MAX_EM = 230
const CAP_TOP = 0.416, BASELINE = 1.125   // libass line box, in em (measured)
const CSS_BASE = 1.0                       // with lineHeight 1.3 the browser puts the baseline 1.0 em down

function bigSplit(text: string): [string, string, string] {
  const raw = (text || "").replace(/\n/g, " ").trim()
  const parts = raw.split("*")
  const sq = (t: string) => t.split(/\s+/).filter(Boolean).join(" ")
  if (parts.length >= 3 && parts[1].trim()) return [sq(parts[0]), sq(parts[1]), sq(parts.slice(2).join(" "))]
  const words = raw.replace(/\*/g, "").split(/\s+/).filter(Boolean)
  if (!words.length) return ["", "", ""]
  const core = words.map((w) => w.replace(/[^\w$%']/g, "").toLowerCase())
  let idx: number[] = []
  const caps = words.map((_, i) => i).filter((i) => i >= 1 && /^[A-Z]/.test(words[i]) && !STOP.has(core[i]))
  if (caps.length) {
    idx = [caps[caps.length - 1]]
    while (idx[0] - 1 >= 1 && caps.includes(idx[0] - 1)) idx.unshift(idx[0] - 1)
  }
  if (!idx.length) { const f = core.findIndex((c) => SERIF_FIRST.test(c)); idx = [f >= 0 ? f : words.length - 1] }
  const i0 = idx[0], i1 = idx[idx.length - 1] + 1
  return [words.slice(0, i0).join(" "), words.slice(i0, i1).join(" "), words.slice(i1).join(" ")]
}

interface BigLayout { lead: [string, number][]; small: number; big: [string, number][]; fs: number; tail: [string, number][] }
function bigLayout(text: string, hs: number, top: number): BigLayout {
  const [lead, punch0, tail] = bigSplit(text)
  const punch = plain(punch0).replace(/[.,;:]+$/, "").toUpperCase()
  const small = Math.round(hs * 0.72)
  const split = (t: string) => (t.trim() ? wrapLines(t, LEAD_FONT, small) : [])
  const leadLines = split(lead), tailLines = split(tail)
  const R = fontR(BIG_FONT), maxw = W - 90
  const width = (t: string) => Math.max(measure(t, BIG_FONT, 100 * R), 1)
  let lines = [punch], em = Math.min(BIG_MAX_EM, (maxw / width(punch)) * 100)
  const ws = punch.split(" ").filter(Boolean)
  if (em < 90 && ws.length > 1) {
    const cands = ws.slice(1).map((_, i) => [ws.slice(0, i + 1).join(" "), ws.slice(i + 1).join(" ")])
    const two = cands.reduce((a, b) => (Math.max(...b.map(width)) < Math.max(...a.map(width)) ? b : a))
    lines = two; em = Math.min(BIG_MAX_EM, (maxw / Math.max(...two.map(width))) * 100)
  }
  em = Math.max(em, 40)
  const fs = Math.round(em * R)
  const sem = small / fontR(LEAD_FONT), pitch = sem * 1.18
  const outLead: [string, number][] = []
  let y = top
  for (const l of leadLines) { outLead.push([l, y]); y += pitch }
  let capY = leadLines.length ? y - pitch + sem * BASELINE + 0.12 * em : y
  const outBig: [string, number][] = []
  for (const l of lines) { outBig.push([l, capY - CAP_TOP * em]); capY += (BASELINE - CAP_TOP) * em + 0.12 * em }
  y = capY - 0.12 * em + 0.1 * em - sem * CAP_TOP
  const outTail: [string, number][] = []
  for (const l of tailLines) { outTail.push([l, y]); y += pitch }
  return { lead: outLead, small, big: outBig, fs, tail: outTail }
}

function kickerBlock(hook: Project["hook"], st: Style) {
  const kickerFont = (st.kicker_font as string) ?? "TikTok Sans Bold Slant"
  const kickerSize = (st.kicker_size as number) ?? 50
  const lines = hook.kicker ? wrapLines(hook.kicker, kickerFont, kickerSize) : []
  return { lines, font: kickerFont, size: kickerSize, h: lines.length ? Math.round(lines.length * (kickerSize / fontR(kickerFont)) * 1.25) + 14 : 0 }
}

/** hook_y that tucks the title's last line behind the top of Cole's head (headY in 1920-tall pixels). */
export function fitHookY(hook: Project["hook"], st: Style, headY: number): number {
  const look = hook.style ?? "clean"
  const kh = kickerBlock(hook, st).h
  let off = 0, cover = 0   // off: from hook_y to the top of the last line's letters; cover: px of it to hide
  if (look === "big") {
    const L = bigLayout(hook.text, st.hook_size, kh)
    const em = L.fs / fontR(BIG_FONT)
    off = L.big[L.big.length - 1][1] + CAP_TOP * em
    cover = 0.45 * (BASELINE - CAP_TOP) * em
  } else if (look === "mixed") {
    const lines = mixedLayout(hook.text, st.hook_size, (st.mix_script as string) ?? "Pacifico")
    let y = kh
    lines.slice(0, -1).forEach((l) => { y += lineH(l) })
    const h = lineH(lines[lines.length - 1] ?? [])
    off = y + 0.2 * h; cover = 0.4 * h
  } else if (look === "flap") {
    const tiles = flapBoard(hook.text, kh + 6)
    const last = tiles.length ? Math.max(...tiles.map((t) => t.y)) : kh
    const th = tiles[0]?.h ?? 100
    off = last; cover = 0.4 * th
  } else {
    const font = (st.hook_font as string) ?? "TikTok Sans Bold"
    const n = wrapLines(hook.text, font, st.hook_size).length
    const pitch = (st.hook_size / fontR(font)) * 1.22
    off = kh + (n - 1) * pitch + 0.25 * pitch; cover = 0.4 * pitch
  }
  // the head top should sit `cover` px below the top of the last line's letters; never above 120 px,
  // where TikTok's and Reels' top bar would cover the kicker (then the head just covers a bit more)
  return Math.round(Math.max(120, Math.min(600, headY - cover - off)))
}

/* When Cole "walks in front" of the title: after it has landed, so it reads first. Mirrors engine/titles.py behind_start(). */
export const BEHIND_FADE = 0.18
export function behindStart(hook: Project["hook"], st: Style): number {
  if (!hook.text || (hook.behind_when ?? "start") !== "after") return 0
  const look = hook.style ?? "clean"
  let t = 0.6
  if (look === "big") {
    t = 0.22 + 0.09 * 2 + 0.35
  } else if (look === "mixed") {
    const n = mixedLayout(hook.text, st.hook_size, (st.mix_script as string) ?? "Pacifico").reduce((a, l) => a + l.length, 0)
    t = (100 + 85 * Math.max(n - 1, 0) + 140) / 1000 + 0.35
  } else if (look === "flap") {
    const lands = flapBoard(hook.text, 0).filter((tl) => tl.ch !== " ").map((tl) => tl.land)
    t = (lands.length ? Math.max(...lands) : 0.6) + 0.3
  }
  return Math.round(Math.max(0, Math.min(t, hook.dur - 0.6)) * 100) / 100
}

/* ---------- the overlay ---------- */
/** part: "all", or with the title behind Cole, "back" (drawn under her) and "front" (drawn over her). */
export default function TitleOverlay({ hook, st, t, k, part = "all" }: { hook: Project["hook"]; st: Style; t: number; k: number; part?: "all" | "front" | "back" }) {
  const hd = hook.dur
  const fadeOut = Math.min(1, Math.max(0, (hd - t) / 0.25))
  const kickerFont = (st.kicker_font as string) ?? "TikTok Sans Bold Slant"
  const kickerSize = (st.kicker_size as number) ?? 50
  let top = st.hook_y
  const kickerLines = hook.kicker ? wrapLines(hook.kicker, kickerFont, kickerSize) : []
  const kickerTop = top
  if (kickerLines.length) top += Math.round(kickerLines.length * (kickerSize / fontR(kickerFont)) * 1.25) + 14
  const look = hook.style ?? "clean"
  const shadow = "0 2px 5px #0007"
  const hookFont = (st.hook_font as string) ?? "TikTok Sans Bold"
  const back = part !== "front", front = part !== "back"
  const showKicker = look === "big" ? front : back
  const white = (st.hook_color as string) ?? "#fff"
  return (
    <div className="pointer-events-none absolute inset-0" style={{ opacity: fadeOut }}>
      {look === "big" && (() => {
        const L = bigLayout(hook.text, st.hook_size, top)
        const sem = L.small / fontR(LEAD_FONT), em = L.fs / fontR(BIG_FONT)
        const smallLine = ([l, y]: [string, number], i: number) => (
          <div key={`s${i}`} className="absolute inset-x-0 whitespace-nowrap text-center" style={{
            top: (y + (BASELINE - CSS_BASE) * sem) * k, fontFamily: LEAD_FONT, fontSize: sem * k, lineHeight: 1.3,
            color: white, textShadow: shadow, opacity: Math.min(1, t / 0.15),
          }}>{l}</div>
        )
        return (
          <>
            {back && L.big.map(([l, y], i) => {
              const a0 = (220 + 90 * i) / 1000
              const u = t - a0
              const sc = u < 0 ? 0.72 : u < 0.2 ? 0.72 + (1.06 - 0.72) * (u / 0.2) : u < 0.3 ? 1.06 - 0.06 * ((u - 0.2) / 0.1) : 1
              return (
                <div key={`b${i}`} className="absolute inset-x-0 whitespace-nowrap text-center" style={{
                  top: (y + (BASELINE - CSS_BASE) * em) * k, fontFamily: BIG_FONT, fontSize: em * k, lineHeight: 1.3,
                  color: white, textShadow: shadow, opacity: Math.min(1, Math.max(0, u / 0.09)),
                  transform: `scale(${sc})`, transformOrigin: "50% 0",
                }}>{l}</div>
              )
            })}
            {front && [...L.lead, ...L.tail].map(smallLine)}
          </>
        )
      })()}
      {showKicker && kickerLines.length > 0 && (
        <div className="absolute inset-x-0 text-center" style={{ top: kickerTop * k, opacity: Math.min(1, t / 0.15), lineHeight: 1.25 }}>
          {kickerLines.map((l, i) => (
            <div key={i} style={{ fontFamily: kickerFont, fontSize: fpx(kickerFont, kickerSize, k), color: st.kicker_color, textShadow: "0 2px 6px #0008" }}>{l}</div>
          ))}
        </div>
      )}
      {back && look === "clean" && (
        <div className="absolute inset-x-0 text-center" style={{ top: top * k, opacity: Math.min(1, t / 0.15), lineHeight: 1.22 }}>
          {wrapLines(hook.text, hookFont, st.hook_size).map((l, i) => (
            <div key={i} style={{ fontFamily: hookFont, fontSize: fpx(hookFont, st.hook_size, k), color: (st.hook_color as string) ?? "#fff", textShadow: shadow }}>{l}</div>
          ))}
        </div>
      )}
      {back && look === "mixed" && (() => {
        let y = top, n = 0
        const sc = 0.92 + 0.08 * Math.min(1, t / 0.26)
        return mixedLayout(hook.text, st.hook_size, (st.mix_script as string) ?? "Pacifico").map((line, li) => {
          const el = (
            <div key={li} className="absolute inset-x-0 flex items-baseline justify-center whitespace-nowrap" style={{ top: y * k, transform: `scale(${sc})`, gap: `0 ${0.28 * (st.hook_size * MIX_SCALE / 1.37) * k}px` }}>
              {line.map((x, wi) => {
                const a0 = (100 + 85 * n++) / 1000
                return (
                  <span key={wi} style={{
                    fontFamily: x.font, fontStyle: x.role === "serif" ? "italic" : "normal", fontSize: fpx(x.font, x.fs, k), lineHeight: 1,
                    color: x.role === "script" ? st.kicker_color : ((st.hook_color as string) ?? "#fff"), textShadow: shadow,
                    opacity: Math.min(1, Math.max(0, (t - a0) / 0.14)),
                  }}>{x.w}</span>
                )
              })}
            </div>
          )
          y += lineH(line)
          return el
        })
      })()}
      {back && look === "flap" && flapBoard(hook.text, top + 6).map((tl) => {
        const vis = Math.min(1, Math.max(0, (t - tl.t0) / 0.12))
        if (vis <= 0) return null
        const ch = flapChar(tl.i, t, tl.land, tl.ch)
        const kk = t < tl.land ? Math.floor(t / FLAP_STEP) * FLAP_STEP : tl.land
        const flip = Math.min(1, 0.25 + 0.75 * ((t - kk) / 0.05))
        const half = Math.floor(tl.h / 2)
        const r = Math.max(4, Math.round(tl.w * 0.12)) * k
        return (
          <div key={tl.i} className="absolute" style={{ left: tl.x * k, top: tl.y * k, width: tl.w * k, height: tl.h * k, opacity: vis, filter: "drop-shadow(0 2px 2px #0007)" }}>
            <div className="absolute inset-x-0 top-0" style={{ height: half * k, background: "#2B3038", borderRadius: `${r}px ${r}px 0 0` }} />
            <div className="absolute inset-x-0 bottom-0" style={{ height: (tl.h - half) * k, background: "#1A1E24", borderRadius: `0 0 ${r}px ${r}px` }} />
            <div className="absolute inset-x-0" style={{ top: (half - 1) * k, height: Math.max(1, 2 * k), background: "#0009" }} />
            {ch !== " " && (
              <div className="absolute inset-0 flex items-center justify-center" style={{
                fontFamily: "TikTok Sans Bold", fontSize: tl.h * 0.62 * k, color: (st.hook_color as string) ?? "#fff",
                transform: `scaleY(${flip})`, lineHeight: 1,
              }}>{ch}</div>
            )}
          </div>
        )
      })}
    </div>
  )
}
