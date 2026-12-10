import { useEffect, useState } from "react"
import { KeyRound, ArrowLeft, Brain, Clapperboard, Film, MapPin } from "lucide-react"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { TooltipProvider } from "@/components/ui/tooltip"
import { api } from "@/lib/api"
import Home from "@/screens/Home"
import Editor from "@/screens/Editor"
import ScriptCoach from "@/screens/ScriptCoach"
import Brand from "@/screens/Brand"
import Trips from "@/screens/Trips"
import { cn } from "@/lib/utils"

export type Look = { logo: "vector" | "sculpted"; title: "script" | "rounded" }
const LOGOS = { vector: "/conch.svg", sculpted: "/brand/conch.png" }
const TITLES = { script: "/cole-curates-title.png", rounded: "/brand/title_rounded.png" }

function loadLook(): Look {
  try { return { logo: "sculpted", title: "script", ...JSON.parse(localStorage.getItem("cc_header") || "{}") } }
  catch { return { logo: "sculpted", title: "script" } }
}

function Pick<T extends string>({ value, options, onChange }: { value: T; options: [T, string, string][]; onChange: (v: T) => void }) {
  return (
    <div className="grid grid-cols-2 gap-2">
      {options.map(([v, src, label]) => (
        <button key={v} onClick={() => onChange(v)}
          className={cn("flex h-20 flex-col items-center justify-center gap-1 rounded-xl border bg-[#08131f] p-2 transition",
            value === v ? "border-[var(--seafoam)]" : "border-border hover:border-muted-foreground")}>
          <img src={src} alt="" className="max-h-10 max-w-full object-contain" />
          <span className="text-[11px] text-muted-foreground">{label}</span>
        </button>
      ))}
    </div>
  )
}

function Settings({ onClose, look, setLook }: { onClose: () => void; look: Look; setLook: (l: Look) => void }) {
  const [key, setKey] = useState("")
  const [hint, setHint] = useState<string | null>(null)
  const [saved, setSaved] = useState(false)
  useEffect(() => { api.settings().then((s) => setHint(s.api_key_hint)) }, [])
  return (
    <div className="fixed inset-0 z-50 grid place-items-center bg-black/60 backdrop-blur-sm" onClick={onClose}>
      <div className="w-[460px] rounded-2xl border border-border bg-card p-6 shadow-2xl" onClick={(e) => e.stopPropagation()}>
        <h2 className="text-lg font-semibold">Settings</h2>
        <p className="mt-1 text-sm text-muted-foreground">
          Your Anthropic API key powers the AI features: story cut, hook lab, plain-words edits, script coach,
          trip shot lists and learn my style. Only text (and a few frames of reference reels you paste) is sent, never your own video.
          The key stays on this Mac.
        </p>
        <label className="mt-4 block text-xs uppercase tracking-wide text-muted-foreground">Anthropic API key</label>
        <Input className="mt-1" type="password" placeholder={hint ? `saved (${hint})` : "sk-ant-..."} value={key}
          onChange={(e) => { setKey(e.target.value); setSaved(false) }} />
        <div className="mt-6 space-y-3 border-t border-border/60 pt-4">
          <div className="text-xs uppercase tracking-wide text-muted-foreground">Header logo</div>
          <Pick value={look.logo} onChange={(logo) => setLook({ ...look, logo })}
            options={[["vector", LOGOS.vector, "Clean conch"], ["sculpted", LOGOS.sculpted, "Sculpted conch"]]} />
          <div className="text-xs uppercase tracking-wide text-muted-foreground">Title lettering</div>
          <Pick value={look.title} onChange={(title) => setLook({ ...look, title })}
            options={[["script", TITLES.script, "Script"], ["rounded", TITLES.rounded, "Bubble"]]} />
        </div>
        <div className="mt-5 flex justify-end gap-2">
          <Button variant="ghost" onClick={onClose}>Close</Button>
          <Button disabled={!key} onClick={async () => { await api.saveKey(key); setSaved(true); setHint("…" + key.slice(-4)); setKey("") }}>
            {saved ? "Saved" : "Save key"}
          </Button>
        </div>
      </div>
    </div>
  )
}

type Route = { screen: "home" } | { screen: "project"; id: string } | { screen: "script" } | { screen: "brand" } | { screen: "trips" }

function parse(): Route {
  const h = window.location.hash
  const m = h.match(/^#\/p\/(.+)$/)
  if (m) return { screen: "project", id: m[1] }
  if (h === "#/script") return { screen: "script" }
  if (h === "#/brand") return { screen: "brand" }
  if (h === "#/trips") return { screen: "trips" }
  return { screen: "home" }
}

export default function App() {
  const [route, setRoute] = useState<Route>(parse())
  useEffect(() => { const f = () => setRoute(parse()); window.addEventListener("hashchange", f); return () => window.removeEventListener("hashchange", f) }, [])
  const go = (hash: string) => { window.location.hash = hash; setRoute(parse()) }
  const [showSettings, setShowSettings] = useState(false)
  const [look, setLookState] = useState<Look>(loadLook())
  const setLook = (l: Look) => { localStorage.setItem("cc_header", JSON.stringify(l)); setLookState(l) }
  const nav = [
    { hash: "", label: "Projects", icon: Film, active: route.screen === "home" || route.screen === "project" },
    { hash: "#/trips", label: "Trip shots", icon: MapPin, active: route.screen === "trips" },
    { hash: "#/script", label: "Script coach", icon: Clapperboard, active: route.screen === "script" },
    { hash: "#/brand", label: "Brand", icon: Brain, active: route.screen === "brand" },
  ]
  return (
    <TooltipProvider>
      <div className="flex h-full flex-col">
        <header className="flex h-16 shrink-0 items-center gap-3 border-b border-border/60 px-5">
          {route.screen === "project" && (
            <Button size="icon" variant="ghost" onClick={() => go("")} aria-label="Back to projects">
              <ArrowLeft />
            </Button>
          )}
          <img src={LOGOS[look.logo]} alt="" className="size-12 shrink-0 object-contain drop-shadow-[0_2px_6px_rgba(0,0,0,0.6)]" />
          <img src={TITLES[look.title]} alt="Cole Curates" draggable={false}
            className={cn("w-auto shrink-0 select-none drop-shadow-[0_3px_5px_rgba(0,0,0,0.5)]", look.title === "script" ? "h-12" : "h-8")} />
          <span className="chrome-3d font-['Bebas_Neue'] text-[30px] leading-none tracking-[0.12em]">STUDIO</span>
          <span className="ml-1 rounded-full border border-[var(--coral)]/50 px-2 py-0.5 text-[10px] uppercase tracking-widest text-[var(--coral)]">v0.3</span>
          <nav className="ml-6 flex gap-1">
            {nav.map((n) => (
              <button key={n.label} onClick={() => go(n.hash)}
                className={cn("flex items-center gap-1.5 rounded-full px-3 py-1.5 text-sm transition",
                  n.active ? "bg-[var(--seafoam)]/15 text-foreground" : "text-muted-foreground hover:text-foreground")}>
                <n.icon className="size-4" /> {n.label}
              </button>
            ))}
          </nav>
          <div className="flex-1" />
          <Button variant="ghost" size="sm" onClick={() => setShowSettings(true)}><KeyRound /> Settings</Button>
        </header>
        <main className="min-h-0 flex-1">
          {route.screen === "project" && <Editor id={route.id} />}
          {route.screen === "home" && <Home onOpen={(id) => go(`#/p/${id}`)} />}
          {route.screen === "script" && <ScriptCoach />}
          {route.screen === "brand" && <Brand />}
          {route.screen === "trips" && <Trips />}
        </main>
        {showSettings && <Settings onClose={() => setShowSettings(false)} look={look} setLook={setLook} />}
      </div>
    </TooltipProvider>
  )
}
