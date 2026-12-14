import { Link, NavLink } from 'react-router-dom'
import { Brain, ShieldCheck, BarChart3 } from 'lucide-react'
import ThemeToggle from './ThemeToggle'

const NAV_BASE = 'flex items-center gap-2 border text-sm px-3 py-2 rounded-xl transition'
const NAV_IDLE = 'bg-slate-100 hover:bg-slate-200 dark:bg-white/5 dark:hover:bg-white/10 border-slate-200 dark:border-white/10 text-slate-600 dark:text-slate-400 hover:text-slate-900 dark:hover:text-slate-200'
const NAV_ACTIVE = 'bg-indigo-50 dark:bg-indigo-500/15 border-indigo-200 dark:border-indigo-500/30 text-indigo-700 dark:text-indigo-300'

const navClass = ({ isActive }) => `${NAV_BASE} ${isActive ? NAV_ACTIVE : NAV_IDLE}`

export default function AppHeader() {
  return (
    <header className="sticky top-0 z-20 border-b border-slate-200 dark:border-white/10 bg-white/90 dark:bg-black/30 backdrop-blur">
      <div className="max-w-5xl mx-auto px-6 py-4 flex items-center justify-between">
        <Link to="/" className="flex items-center gap-3">
          <div className="w-9 h-9 rounded-xl bg-indigo-100 dark:bg-indigo-500/20 border border-indigo-200 dark:border-indigo-500/30 flex items-center justify-center">
            <Brain className="w-5 h-5 text-indigo-600 dark:text-indigo-400" />
          </div>
          <div>
            <p className="text-slate-900 dark:text-slate-100 font-bold text-sm leading-none">HCL Eval Platform</p>
            <p className="text-slate-500 text-xs">AI-powered candidate assessment</p>
          </div>
        </Link>
        <div className="flex items-center gap-2">
          <ThemeToggle />
          <NavLink to="/hr" className={navClass} aria-label="HR Portal">
            <ShieldCheck className="w-4 h-4" /> <span className="hidden sm:inline">HR Portal</span>
          </NavLink>
          <NavLink to="/supply-demand" className={navClass} aria-label="Supply vs Demand">
            <BarChart3 className="w-4 h-4" /> <span className="hidden sm:inline">Supply vs Demand</span>
          </NavLink>
        </div>
      </div>
    </header>
  )
}
