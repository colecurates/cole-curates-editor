import { useCallback, useEffect, useMemo, useRef, useState } from "react"
import { api, type Project, type Word } from "@/lib/api"
import StoryList from "@/components/studio/StoryList"
import Preview from "@/components/studio/Preview"
import StylePanel from "@/components/studio/StylePanel"
import { AILoader } from "@/components/studio/shims"

export default function Editor({ id }: { id: string }) {
  const [project, setProject] = useState<Project | null>(null)
  const [words, setWords] = useState<Word[]>([])
  const [saving, setSaving] = useState(false)
  const timer = useRef<number | undefined>(undefined)

  const reload = useCallback(async () => {
    const [p, w] = await Promise.all([api.project(id), api.words(id)])
    setProject(p); setWords(w)
  }, [id])
  useEffect(() => { reload() }, [reload])

  // optimistic local edits + debounced autosave
  const update = useCallback((patch: Partial<Project>) => {
    setProject((p) => {
      if (!p) return p
      const next = { ...p, ...patch }
      window.clearTimeout(timer.current)
      setSaving(true)
      timer.current = window.setTimeout(async () => {
        await api.save(id, {
          sentences: next.sentences, order: next.order, hook: next.hook, style: next.style, fixes: next.fixes, name: next.name,
          cards: next.cards ?? [], emphasis: next.emphasis ?? [], checked: next.checked ?? [], settings: next.settings ?? {},
        })
        setSaving(false)
      }, 500)
      return next
    })
  }, [id])

  const kept = useMemo(() => {
    if (!project) return { secs: 0, count: 0 }
    const byId = new Map(project.sentences.map((s) => [s.id, s]))
    let secs = 0, count = 0
    for (const sid of project.order) {
      const s = byId.get(sid)
      if (s?.keep) { secs += s.end - s.start + 0.3; count++ }
    }
    return { secs, count }
  }, [project])

  if (!project) return <div className="grid h-full place-items-center"><AILoader label="Opening project" /></div>

  return (
    <div className="grid h-full min-h-0 grid-cols-[minmax(420px,1fr)_auto_360px] gap-0">
      <StoryList project={project} words={words} update={update} kept={kept} onReload={reload} saving={saving} />
      <Preview project={project} words={words} />
      <StylePanel project={project} words={words} update={update} onReload={reload} />
    </div>
  )
}
