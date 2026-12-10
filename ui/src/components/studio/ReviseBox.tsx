import { useState } from "react"
import { MessageSquareText } from "lucide-react"
import { Input } from "@/components/ui/input"
import { api, pollJob, type Project } from "@/lib/api"
import { SmoothButton } from "./shims"

/** "Make the captions bigger and cut the airport part": plain-words edits, done by Claude. */
export default function ReviseBox({ project, onReload }: { project: Project; onReload: () => Promise<void> }) {
  const [note, setNote] = useState("")
  const [running, setRunning] = useState(false)
  const [msg, setMsg] = useState<{ ok: boolean; text: string } | null>(null)
  const last = project.revisions?.[project.revisions.length - 1]

  const run = async () => {
    if (!note.trim() || running) return
    setRunning(true); setMsg(null)
    try {
      const job = await api.revise(project.id, note)
      const done = await pollJob(job.id, () => {})
      await onReload()
      setMsg({ ok: true, text: String(done.result?.summary ?? "Done.") })
      setNote("")
    } catch (e) { setMsg({ ok: false, text: (e as Error).message }) }
    setRunning(false)
  }

  return (
    <div className="rounded-xl border border-border bg-card/70 p-3">
      <div className="flex items-center gap-2 text-sm font-medium">
        <MessageSquareText className="size-4 text-[var(--carib)]" /> Tell it what to change
      </div>
      <div className="mt-2 flex gap-2">
        <Input value={note} disabled={running} placeholder='"make the hook bigger and cut the airport part"'
          onChange={(e) => setNote(e.target.value)} onKeyDown={(e) => { if (e.key === "Enter") run() }} />
        <SmoothButton size="sm" loading={running} disabled={!note.trim()} onClick={run}>{running ? "Editing…" : "Do it"}</SmoothButton>
      </div>
      {msg && <div className={msg.ok ? "mt-2 text-xs text-[var(--seafoam)]" : "mt-2 text-xs text-[var(--coral)]"}>{msg.text}</div>}
      {!msg && last && <div className="mt-2 truncate text-[11px] text-muted-foreground">Last change: {last.summary}</div>}
    </div>
  )
}
