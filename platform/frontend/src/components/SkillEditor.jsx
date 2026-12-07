import { useState } from 'react'
import { X, Plus } from 'lucide-react'

export default function SkillEditor({ skills, onChange }) {
  const [draft, setDraft] = useState('')

  const add = () => {
    const parts = draft.split(',').map((s) => s.trim()).filter(Boolean)
    if (!parts.length) return
    const existing = new Set(skills.map((s) => s.toLowerCase()))
    const next = [...skills]
    parts.forEach((p) => {
      if (!existing.has(p.toLowerCase())) { existing.add(p.toLowerCase()); next.push(p) }
    })
    onChange(next)
    setDraft('')
  }

  return (
    <div className="mt-4">
      <div className="flex flex-wrap gap-2">
        {skills.map((s) => (
          <span key={s} className="inline-flex items-center gap-1 px-3 py-1 rounded-lg bg-sky-50 dark:bg-sky-500/15 border border-sky-200 dark:border-sky-500/25 text-sky-700 dark:text-sky-300 text-xs font-medium">
            {s}
            <button type="button" onClick={() => onChange(skills.filter((x) => x !== s))} className="cursor-pointer hover:text-red-500" aria-label={`Remove ${s}`}>
              <X className="w-3 h-3" />
            </button>
          </span>
        ))}
      </div>
      <div className="flex gap-2 mt-3">
        <input
          type="text"
          value={draft}
          onChange={(e) => setDraft(e.target.value)}
          onKeyDown={(e) => { if (e.key === 'Enter') { e.preventDefault(); add() } }}
          placeholder="Add a skill missed by the scan (e.g. AEM, Sitecore)"
          className="flex-1 bg-white dark:bg-white/5 border border-slate-200 dark:border-white/10 rounded-xl px-3 py-2 text-slate-900 dark:text-slate-200 placeholder-slate-400 focus:outline-none focus:border-indigo-500 text-xs"
        />
        <button type="button" onClick={add} className="px-3 py-2 rounded-xl bg-sky-500 text-white text-xs font-medium flex items-center gap-1 cursor-pointer">
          <Plus className="w-3 h-3" /> Add
        </button>
      </div>
    </div>
  )
}
