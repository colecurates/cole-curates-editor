import { useEffect, useState } from "react"
import { KeyRound, ArrowLeft } from "lucide-react"
import LiquidMetal from "@/components/smoothui/liquid-metal"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { TooltipProvider } from "@/components/ui/tooltip"
import { api } from "@/lib/api"
import Home from "@/screens/Home"
import Editor from "@/screens/Editor"

function Settings({ onClose }: { onClose: () => void }) {
  const [key, setKey] = useState("")
  const [hint, setHint] = useState<string | null>(null)
  const [saved, setSaved] = useState(false)
  useEffect(() => { api.settings().then((s) => setHint(s.api_key_hint)) }, [])
  return (
    <div className="fixed inset-0 z-50 grid place-items-center bg-black/60 backdrop-blur-sm" onClick={onClose}>
      <div className="w-[460px] rounded-2xl border border-border bg-card p-6 shadow-2xl" onClick={(e) => e.stopPropagation()}>
        <h2 className="text-lg font-semibold">Settings</h2>
        <p className="mt-1 text-sm text-muted-foreground">
          Your Anthropic API key powers <b>AI story cut</b>. Only your transcript text is sent, never your video.
          The key stays on this Mac.
        </p>
        <label className="mt-4 block text-xs uppercase tracking-wide text-muted-foreground">Anthropic API key</label>
        <Input className="mt-1" type="password" placeholder={hint ? `saved (${hint})` : "sk-ant-..."} value={key}
          onChange={(e) => { setKey(e.target.value); setSaved(false) }} />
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

export default function App() {
  const fromHash = () => (window.location.hash.match(/^#\/p\/(.+)$/)?.[1] ?? null)
  const [projectId, setPid] = useState<string | null>(fromHash())
  useEffect(() => { const f = () => setPid(fromHash()); window.addEventListener("hashchange", f); return () => window.removeEventListener("hashchange", f) }, [])
  const setProjectId = (id: string | null) => { window.location.hash = id ? `#/p/${id}` : "" ; setPid(id) }
  const [showSettings, setShowSettings] = useState(false)
  return (
    <TooltipProvider>
      <div className="flex h-full flex-col">
        <header className="flex h-14 shrink-0 items-center gap-3 border-b border-border/60 px-5">
          {projectId && (
            <Button size="icon" variant="ghost" onClick={() => setProjectId(null)} aria-label="Back to projects">
              <ArrowLeft />
            </Button>
          )}
          <LiquidMetal variant="chrome" className="size-8 shrink-0 overflow-hidden rounded-full border border-white/20" speed={0.6} />
          <span className="chrome-text font-['Bebas_Neue'] text-[30px] leading-none tracking-wide">COLE CURATES STUDIO</span>
          <span className="ml-1 rounded-full border border-[var(--coral)]/50 px-2 py-0.5 text-[10px] uppercase tracking-widest text-[var(--coral)]">v0.1</span>
          <div className="flex-1" />
          <Button variant="ghost" size="sm" onClick={() => setShowSettings(true)}><KeyRound /> Settings</Button>
        </header>
        <main className="min-h-0 flex-1">
          {projectId ? <Editor id={projectId} /> : <Home onOpen={setProjectId} />}
        </main>
        {showSettings && <Settings onClose={() => setShowSettings(false)} />}
      </div>
    </TooltipProvider>
  )
}
