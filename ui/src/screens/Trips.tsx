import { useEffect, useMemo, useState } from "react"
import { MapPin, Smartphone, Copy, Check, Trash2, Pencil, Clapperboard, X, Sparkles } from "lucide-react"
import { Input } from "@/components/ui/input"
import { Textarea } from "@/components/ui/textarea"
import { Switch } from "@/components/ui/switch"
import { api, pollJob, tripApi, type Trip, type TripSummary, type TripPlace, type TripKind, type SentTrip } from "@/lib/api"
import { SiriOrb, SmoothButton, ORB_COLORS } from "@/components/studio/shims"
import { cn } from "@/lib/utils"

const KIND: Record<TripKind, { label: string; color: string }> = {
  arrival: { label: "Arrival", color: "var(--seafoam)" },
  detail: { label: "Detail", color: "var(--coral)" },
  reaction: { label: "Reaction", color: "var(--carib)" },
}

/** Before a trip: one short capture window per place, so you film for two minutes and then live it. */
export default function Trips() {
  const [name, setName] = useState("")
  const [places, setPlaces] = useState("")
  const [vibe, setVibe] = useState("")
  const [hasKey, setHasKey] = useState(false)
  const [useAi, setUseAi] = useState(true)
  const [running, setRunning] = useState(false)
  const [err, setErr] = useState<string | null>(null)
  const [list, setList] = useState<TripSummary[]>([])
  const [trip, setTrip] = useState<Trip | null>(null)

  useEffect(() => {
    api.settings().then((s) => { setHasKey(s.has_api_key); setUseAi(s.has_api_key) }).catch(() => {})
    tripApi.list().then((l) => { setList(l); if (l[0]) tripApi.get(l[0].id).then(setTrip).catch(() => {}) }).catch(() => {})
  }, [])

  const lines = places.split("\n").filter((l) => l.trim())
  const make = async () => {
    setRunning(true); setErr(null)
    try {
      const r = await tripApi.make(name, lines, vibe, useAi && hasKey)
      const t = r.trip ?? ((await pollJob(r.job!.id, () => {})).result as unknown as Trip)
      setTrip(t)
      setList(await tripApi.list())
    } catch (e) { setErr((e as Error).message) }
    setRunning(false)
  }

  const update = async (patch: Partial<Pick<Trip, "name" | "checked" | "plan">>) => {
    if (!trip) return
    setTrip({ ...trip, ...patch } as Trip)
    const saved = await tripApi.save(trip.id, patch)
    setTrip(saved)
    setList((l) => l.map((x) => x.id === saved.id ? { ...x, name: saved.name, done: Object.values(saved.checked).filter(Boolean).length } : x))
  }

  const remove = async () => {
    if (!trip) return
    await tripApi.remove(trip.id)
    const l = await tripApi.list()
    setList(l); setTrip(l[0] ? await tripApi.get(l[0].id) : null)
  }

  return (
    <div className="grid h-full min-h-0 grid-cols-[400px_1fr]">
      <section className="flex min-h-0 flex-col gap-4 overflow-y-auto border-r border-border/60 p-5">
        <div>
          <div className="font-['Bebas_Neue'] text-3xl tracking-wide">Trip shot list</div>
          <p className="text-sm text-muted-foreground">
            Plan before you go so you don't have to think while you're there. Every place gets one capture window:
            three clips in about two minutes, then the phone goes away and you just enjoy it.
          </p>
        </div>
        <Input value={name} onChange={(e) => setName(e.target.value)} placeholder="Trip name, e.g. Tulum girls trip" />
        <div className="space-y-1.5">
          <Textarea rows={7} value={places} onChange={(e) => setPlaces(e.target.value)}
            placeholder={"One place per line. Add a note after a dash.\nPlaya Paraiso - sunset swim\nHartwood - dinner\nCenote Dos Ojos - snorkel\nCasa Malca - our hotel"} />
          <div className="text-[11px] text-muted-foreground">{lines.length} {lines.length === 1 ? "place" : "places"} · up to 12</div>
        </div>
        <Input value={vibe} onChange={(e) => setVibe(e.target.value)} placeholder="What's this trip about? e.g. first solo trip, budget, bougie for less" />
        <label className={cn("flex items-center justify-between gap-3 rounded-xl border border-border/70 px-3 py-2.5 text-sm", !hasKey && "opacity-70")}>
          <span>
            <span className="flex items-center gap-1.5"><Sparkles className="size-3.5 text-[var(--seafoam)]" /> Plan it with Claude</span>
            <span className="block text-[11px] text-muted-foreground">
              {hasKey ? "Hooks and shots written for each place, in your voice." : "Add your API key in Settings to turn this on. The built-in plan works without it."}
            </span>
          </span>
          <Switch checked={useAi && hasKey} disabled={!hasKey} onCheckedChange={setUseAi} />
        </label>
        <div className="flex items-center gap-3">
          {running && <SiriOrb size="44px" state="thinking" colors={ORB_COLORS} />}
          <SmoothButton loading={running} disabled={lines.length === 0} onClick={make}>
            <MapPin /> {running ? "Planning your windows…" : "Make my shot list"}
          </SmoothButton>
        </div>
        {err && <div className="text-sm text-[var(--coral)]">{err}</div>}
        {list.length > 0 && (
          <div className="space-y-1.5">
            <div className="text-xs uppercase tracking-wide text-muted-foreground">Your trips</div>
            {list.map((t) => (
              <button key={t.id} onClick={() => tripApi.get(t.id).then(setTrip)}
                className={cn("flex w-full items-center gap-2 rounded-lg px-2.5 py-1.5 text-left text-xs",
                  trip?.id === t.id ? "bg-muted text-foreground" : "text-muted-foreground hover:bg-muted/60")}>
                <span className="min-w-0 flex-1 truncate">{t.name}</span>
                <span className="shrink-0 tabular-nums">{t.done}/{t.total}</span>
              </button>
            ))}
          </div>
        )}
      </section>

      <section className="min-h-0 overflow-y-auto p-6">
        {running && <div className="grid h-full place-items-center"><SiriOrb size="140px" state="thinking" colors={ORB_COLORS} /></div>}
        {!running && !trip && (
          <div className="grid h-full place-items-center text-center text-sm text-muted-foreground">
            <div className="max-w-sm space-y-2">
              <p>Your shot list shows up here, one card per place.</p>
              <p>Send it to your phone before you leave, so on the trip you never have to open this app.</p>
            </div>
          </div>
        )}
        {!running && trip && <TripView key={trip.id} trip={trip} update={update} remove={remove} />}
      </section>
    </div>
  )
}

function TripView({ trip, update, remove }: {
  trip: Trip
  update: (p: Partial<Pick<Trip, "name" | "checked" | "plan">>) => Promise<void>
  remove: () => Promise<void>
}) {
  const [sent, setSent] = useState<SentTrip | null>(null)
  const [sending, setSending] = useState(false)
  const [confirmDel, setConfirmDel] = useState(false)
  const [big, setBig] = useState<number | null>(null)
  const total = trip.plan.locations.reduce((n, l) => n + l.shots.length, 0)
  const done = Object.values(trip.checked).filter(Boolean).length
  const v = useMemo(() => `${trip.updated}`, [trip.updated])

  const toggle = (k: string) => update({ checked: { ...trip.checked, [k]: !trip.checked[k] } })
  const setPlace = (i: number, p: TripPlace) => {
    const locations = trip.plan.locations.map((l, j) => (j === i ? p : l))
    update({ plan: { ...trip.plan, locations } })
  }
  const send = async () => {
    setSending(true)
    try { setSent(await tripApi.send(trip.id)) } finally { setSending(false) }
  }

  return (
    <div className="mx-auto max-w-5xl space-y-5">
      <div className="flex flex-wrap items-end gap-3">
        <div className="min-w-0 flex-1">
          <div className="font-['Bebas_Neue'] text-4xl leading-none tracking-wide">{trip.name}</div>
          <div className="mt-1.5 text-sm text-muted-foreground">
            {trip.plan.locations.length} places · <span className="tabular-nums text-foreground">{done} of {total}</span> clips captured ·{" "}
            {trip.source === "claude" ? "planned by Claude" : "built-in plan"}
          </div>
        </div>
        <SmoothButton loading={sending} onClick={send}><Smartphone /> Send to phone</SmoothButton>
        <CopyBtn get={async () => (await tripApi.text(trip.id)).text} label="Copy as text" />
        {confirmDel
          ? <SmoothButton size="sm" variant="outline" onClick={remove}><Trash2 /> Delete this trip?</SmoothButton>
          : <SmoothButton size="sm" variant="ghost" onClick={() => setConfirmDel(true)} aria-label="Delete trip"><Trash2 /></SmoothButton>}
      </div>

      <p className="rounded-xl border border-[var(--seafoam)]/30 bg-[var(--seafoam)]/[0.06] px-4 py-3 text-sm italic text-foreground/90">
        {trip.plan.reminder}
      </p>

      {sent && (
        <div className="flex items-start gap-3 rounded-xl border border-[var(--carib)]/40 bg-[var(--carib)]/[0.07] px-4 py-3 text-sm">
          <Smartphone className="mt-0.5 size-4 shrink-0 text-[var(--carib)]" />
          <div className="flex-1">
            {sent.icloud
              ? <>Saved {sent.files.length} phone cards to <b>iCloud Drive › Cole Curates › Shot lists</b>. On your iPhone open the Files app, then save the one for today to Photos and set it as your lock screen.</>
              : <>Saved {sent.files.length} phone cards and opened the folder. AirDrop them to your iPhone, then set today's card as your lock screen.</>}
          </div>
          <button onClick={() => setSent(null)} className="text-muted-foreground hover:text-foreground" aria-label="Dismiss"><X className="size-4" /></button>
        </div>
      )}

      <div className="grid gap-4 xl:grid-cols-2">
        {trip.plan.locations.map((p, i) => (
          <PlaceCard key={i} i={i} place={p} checked={trip.checked} onToggle={toggle} onChange={(np) => setPlace(i, np)}
            card={tripApi.cardUrl(trip.id, i, v)} onBig={() => setBig(i)} />
        ))}
      </div>

      {big !== null && (
        <div className="fixed inset-0 z-50 grid place-items-center bg-black/70 p-6" onClick={() => setBig(null)}>
          <img src={tripApi.cardUrl(trip.id, big, v)} alt="" className="h-[calc(100vh-3rem)] w-auto rounded-[2.2rem] border border-white/10 shadow-2xl" />
        </div>
      )}
    </div>
  )
}

function PlaceCard({ i, place, checked, onToggle, onChange, card, onBig }: {
  i: number; place: TripPlace; checked: Record<string, boolean>; onToggle: (k: string) => void
  onChange: (p: TripPlace) => void; card: string; onBig: () => void
}) {
  const [edit, setEdit] = useState(false)
  const [draft, setDraft] = useState<TripPlace>(place)
  useEffect(() => setDraft(place), [place])
  const doneHere = place.shots.filter((_, j) => checked[`${i}-${j}`]).length

  const toScript = (hook: string) => {
    localStorage.setItem("cc_script_prefill", `${hook}\n\n(video from ${place.name})`)
    window.location.hash = "#/script"
  }

  return (
    <div className={cn("rounded-2xl border p-4 transition", doneHere === place.shots.length ? "border-[var(--seafoam)]/50" : "border-border/70")}>
      <div className="flex gap-4">
        <div className="min-w-0 flex-1">
          <div className="flex items-center gap-2">
            <span className="font-mono text-xs text-muted-foreground">{i + 1}</span>
            <div className="min-w-0 flex-1 truncate font-['Bebas_Neue'] text-2xl leading-none tracking-wide">{place.name}</div>
            <span className="text-xs tabular-nums text-muted-foreground">{doneHere}/{place.shots.length}</span>
            <button onClick={() => { if (edit) onChange(draft); setEdit(!edit) }}
              className={cn("rounded-md p-1 text-muted-foreground hover:text-foreground", edit && "text-[var(--seafoam)]")}
              aria-label={edit ? "Save" : "Edit"}>{edit ? <Check className="size-4" /> : <Pencil className="size-3.5" />}</button>
          </div>

          <ul className="mt-3 space-y-3">
            {(edit ? draft : place).shots.map((s, j) => {
              const k = `${i}-${j}`
              const on = !!checked[k]
              return (
                <li key={j} className="flex gap-3">
                  <button onClick={() => onToggle(k)} aria-label={on ? "Mark not captured" : "Mark captured"}
                    className="mt-0.5 grid size-5 shrink-0 place-items-center rounded-md border-2 transition"
                    style={{ borderColor: KIND[s.kind].color, background: on ? KIND[s.kind].color : "transparent" }}>
                    {on && <Check className="size-3.5 text-[#08131f]" strokeWidth={3} />}
                  </button>
                  <div className="min-w-0 flex-1">
                    <div className="text-[10px] font-semibold uppercase tracking-[0.18em]" style={{ color: KIND[s.kind].color }}>
                      {KIND[s.kind].label} · {s.seconds}s
                    </div>
                    {edit ? (
                      <div className="mt-1 space-y-1">
                        <Input value={s.shot} onChange={(e) => setDraft({ ...draft, shots: draft.shots.map((x, n) => n === j ? { ...x, shot: e.target.value } : x) })} />
                        <Input value={s.tip} className="text-xs" onChange={(e) => setDraft({ ...draft, shots: draft.shots.map((x, n) => n === j ? { ...x, tip: e.target.value } : x) })} />
                      </div>
                    ) : (
                      <>
                        <div className={cn("text-sm font-medium", on && "text-muted-foreground line-through decoration-1")}>{s.shot}</div>
                        <div className="text-xs text-muted-foreground">{s.tip}</div>
                      </>
                    )}
                  </div>
                </li>
              )
            })}
          </ul>

          <div className="mt-4 border-t border-border/60 pt-3">
            <div className="text-[10px] font-semibold uppercase tracking-[0.18em] text-[var(--seafoam)]">Hooks</div>
            <ul className="mt-1.5 space-y-1.5">
              {(edit ? draft : place).hooks.map((h, n) => (
                <li key={n} className="group flex items-start gap-2 text-sm">
                  {edit ? (
                    <Input value={h} onChange={(e) => setDraft({ ...draft, hooks: draft.hooks.map((x, m) => m === n ? e.target.value : x) })} />
                  ) : (
                    <>
                      <span className="flex-1 italic text-foreground/90">“{h}”</span>
                      <CopyBtn get={async () => h} small />
                      <button onClick={() => toScript(h)} title="Open in Script coach"
                        className="rounded-md p-1 text-muted-foreground opacity-0 transition hover:text-foreground group-hover:opacity-100">
                        <Clapperboard className="size-3.5" />
                      </button>
                    </>
                  )}
                </li>
              ))}
            </ul>
          </div>
        </div>
        <button onClick={onBig} title="Phone card" className="hidden shrink-0 self-start sm:block">
          <img src={card} alt="" loading="lazy" className="w-[92px] rounded-xl border border-white/10 shadow-lg transition hover:scale-[1.03]" />
          <div className="mt-1 text-center text-[10px] text-muted-foreground">phone card</div>
        </button>
      </div>
    </div>
  )
}

function CopyBtn({ get, label, small }: { get: () => Promise<string>; label?: string; small?: boolean }) {
  const [ok, setOk] = useState(false)
  const copy = async () => { await navigator.clipboard.writeText(await get()); setOk(true); setTimeout(() => setOk(false), 1500) }
  if (small) {
    return (
      <button onClick={copy} title="Copy" className="rounded-md p-1 text-muted-foreground opacity-0 transition hover:text-foreground group-hover:opacity-100">
        {ok ? <Check className="size-3.5" /> : <Copy className="size-3.5" />}
      </button>
    )
  }
  return <SmoothButton size="sm" variant="outline" onClick={copy}>{ok ? <Check /> : <Copy />} {ok ? "Copied" : label}</SmoothButton>
}
