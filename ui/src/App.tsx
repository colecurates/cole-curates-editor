import { useEffect, useState } from "react"
import { KeyRound, ArrowLeft, Brain, Clapperboard, Film, MapPin, Sun, Send, TrendingUp } from "lucide-react"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { TooltipProvider } from "@/components/ui/tooltip"
import { api } from "@/lib/api"
import Home from "@/screens/Home"
import Editor from "@/screens/Editor"
import ScriptCoach from "@/screens/ScriptCoach"
import Brand from "@/screens/Brand"
import Trips from "@/screens/Trips"
import Today from "@/screens/Today"
import Posts from "@/screens/Posts"
import Growth from "@/screens/Growth"
import { cn } from "@/lib/utils"

export type Look = { logo: "chrome" | "vector" | "sculpted"; title: "chrome3d" | "script" | "rounded" }
const LOGOS = { chrome: "/brand/conch_chrome.png", vector: "/conch.svg", sculpted: "/brand/conch.png" }
const TITLES = { chrome3d: "/brand/title_chrome.png", script: "/cole-curates-title.png", rounded: "/brand/title_rounded.png" }

function loadLook(): Look {
  // v0.5 header: realistic chrome conch + 3D chrome lettering (new storage key so everyone starts on it)
  try { return { logo: "chrome", title: "chrome3d", ...JSON.parse(localStorage.getItem("cc_header2") || "{}") } }
  catch { return { logo: "chrome", title: "chrome3d" } }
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
            options={[["chrome", LOGOS.chrome, "Chrome conch"], ["vector", LOGOS.vector, "Clean conch"], ["sculpted", LOGOS.sculpted, "Old sculpted"]]} />
          <div className="text-xs uppercase tracking-wide text-muted-foreground">Title lettering</div>
          <Pick value={look.title} onChange={(title) => setLook({ ...look, title })}
            options={[["chrome3d", TITLES.chrome3d, "3D chrome"], ["script", TITLES.script, "Your logo photo"], ["rounded", TITLES.rounded, "Bubble"]]} />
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

type Route = { screen: "today" } | { screen: "home" } | { screen: "project"; id: string } | { screen: "script" } | { screen: "brand" } | { screen: "trips" }
  | { screen: "post"; id?: string } | { screen: "growth"; tab: "numbers" | "deals" | "setup" }

function parse(): Route {
  const h = window.location.hash
  const m = h.match(/^#\/p\/(.+)$/)
  if (m) return { screen: "project", id: m[1] }
  const pm = h.match(/^#\/post(?:\/(.+))?$/)
  if (pm) return { screen: "post", id: pm[1] }
  const gm = h.match(/^#\/growth(?:\/(deals|setup))?$/)
  if (gm) return { screen: "growth", tab: (gm[1] as "deals" | "setup") ?? "numbers" }
  if (h === "#/projects") return { screen: "home" }
  if (h === "#/script") return { screen: "script" }
  if (h === "#/brand") return { screen: "brand" }
  if (h === "#/trips") return { screen: "trips" }
  return { screen: "today" }
}

export default function App() {
  const [route, setRoute] = useState<Route>(parse())
  useEffect(() => { const f = () => setRoute(parse()); window.addEventListener("hashchange", f); return () => window.removeEventListener("hashchange", f) }, [])
  const go = (hash: string) => { window.location.hash = hash; setRoute(parse()) }
  const [showSettings, setShowSettings] = useState(false)
  const [look, setLookState] = useState<Look>(loadLook())
  const setLook = (l: Look) => { localStorage.setItem("cc_header2", JSON.stringify(l)); setLookState(l) }
  const nav = [
    { hash: "", label: "Today", icon: Sun, active: route.screen === "today" },
    { hash: "#/projects", label: "Edit", icon: Film, active: route.screen === "home" || route.screen === "project" },
    { hash: "#/post", label: "Post", icon: Send, active: route.screen === "post" },
    { hash: "#/growth", label: "Growth", icon: TrendingUp, active: route.screen === "growth" },
    { hash: "#/trips", label: "Trip shots", icon: MapPin, active: route.screen === "trips" },
    { hash: "#/script", label: "Script coach", icon: Clapperboard, active: route.screen === "script" },
    { hash: "#/brand", label: "Brand", icon: Brain, active: route.screen === "brand" },
  ]
  return (
    <TooltipProvider>
      <div className="flex h-full flex-col">
        <header className="flex h-[72px] shrink-0 items-center gap-4 border-b border-border/60 px-6">
          {route.screen === "project" && (
            <Button size="icon" variant="ghost" onClick={() => go("#/projects")} aria-label="Back to projects">
              <ArrowLeft />
            </Button>
          )}
          <img src={LOGOS[look.logo]} alt="" className="h-11 w-auto shrink-0 object-contain drop-shadow-[0_2px_6px_rgba(0,0,0,0.6)]" />
          <div className="flex shrink-0 items-end gap-2.5">
            <img src={TITLES[look.title]} alt="Cole Curates" draggable={false}
              className={cn("w-auto shrink-0 select-none drop-shadow-[0_3px_5px_rgba(0,0,0,0.5)]", look.title === "rounded" ? "h-8" : "h-11")} />
            <span className="chrome-3d mb-1 text-[15px] font-black leading-none tracking-[0.32em]">STUDIO</span>
            <span className="mb-1 text-[10px] font-medium tracking-wider text-muted-foreground">v0.7</span>
          </div>
          <nav className="ml-6 flex gap-1">
            {nav.map((n) => (
              <button key={n.label} onClick={() => go(n.hash)}
                className={cn("flex items-center gap-1.5 whitespace-nowrap rounded-full px-2.5 py-1.5 text-sm transition",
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
          {route.screen === "today" && <Today go={go} />}
          {route.screen === "post" && <Posts id={route.id} go={go} />}
          {route.screen === "growth" && <Growth tab={route.tab} go={go} />}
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
