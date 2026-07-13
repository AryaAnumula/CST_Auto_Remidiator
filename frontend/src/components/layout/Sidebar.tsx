import React from "react"
import { NavLink } from "react-router-dom"
import {
  LayoutDashboard,
  Binary,
  ShieldAlert,
  GitPullRequest,
  FileCheck2,
  BookOpen,
  Settings as SettingsIcon,
  FileText,
  Menu,
  ChevronLeft,
} from "lucide-react"
import { useSettingsStore } from "../../store/settings"

interface NavItem {
  name: string
  to: string
  icon: React.ComponentType<{ className?: string }>
}

const navItems: NavItem[] = [
  { name: "Compiler Dashboard", to: "/", icon: LayoutDashboard },
  { name: "Workflow Analysis", to: "/analyze", icon: ShieldAlert },
  { name: "Remediation Preview", to: "/remediate", icon: GitPullRequest },
  { name: "Compiler Pipeline", to: "/pipeline", icon: Binary },
  { name: "Compiler Certification", to: "/certification", icon: FileCheck2 },
  { name: "Export Reports", to: "/reports", icon: FileText },
  { name: "Documentation", to: "/docs", icon: BookOpen },
  { name: "Settings", to: "/settings", icon: SettingsIcon },
]

export const Sidebar: React.FC = () => {
  const { sidebarCollapsed, setSidebarCollapsed } = useSettingsStore()

  const toggleCollapse = () => {
    setSidebarCollapsed(!sidebarCollapsed)
    // Dispatch window resize event so editor and charts adjust
    setTimeout(() => {
      window.dispatchEvent(new Event("resize"))
    }, 100)
  }

  return (
    <aside
      className={`${
        sidebarCollapsed ? "w-16" : "w-64"
      } bg-sidebar border-r border-border flex flex-col h-full shrink-0 select-none transition-all duration-300`}
      role="complementary"
    >
      {/* Brand Header */}
      <div className={`h-16 flex items-center border-b border-border ${sidebarCollapsed ? "justify-center" : "px-6 justify-between"}`}>
        {!sidebarCollapsed ? (
          <>
            <div className="flex items-center space-x-3">
              <div className="bg-primary/10 border border-primary/20 p-1.5 rounded-lg text-primary">
                <Binary className="h-5 w-5 text-emerald-500" />
              </div>
              <div>
                <h2 className="font-bold text-sm tracking-tight text-white leading-none">CST Remediation</h2>
                <span className="text-[10px] text-slate-500 font-mono mt-1 block">DEVSECOPS ENGINE</span>
              </div>
            </div>
            <button
              onClick={toggleCollapse}
              className="text-slate-400 hover:text-slate-200 cursor-pointer p-1 rounded-md hover:bg-zinc-800 transition-colors"
              title="Collapse Sidebar"
              aria-label="Collapse Sidebar"
            >
              <ChevronLeft className="h-4 w-4" />
            </button>
          </>
        ) : (
          <button
            onClick={toggleCollapse}
            className="text-slate-400 hover:text-slate-200 cursor-pointer p-1.5 rounded-lg bg-primary/10 border border-primary/20 hover:bg-zinc-800 transition-colors"
            title="Expand Sidebar"
            aria-label="Expand Sidebar"
          >
            <Menu className="h-5 w-5 text-emerald-500" />
          </button>
        )}
      </div>

      {/* Navigation List */}
      <nav className={`flex-1 ${sidebarCollapsed ? "px-2" : "px-4"} py-6 space-y-1 overflow-y-auto`} role="navigation" aria-label="Sidebar Navigation">
        {navItems.map((item) => (
          <NavLink
            key={item.to}
            to={item.to}
            aria-label={item.name}
            title={sidebarCollapsed ? item.name : undefined}
            className={({ isActive }) =>
              `flex items-center rounded-lg text-sm font-medium transition-all ${
                sidebarCollapsed ? "justify-center p-3" : "space-x-3 px-3 py-2.5"
              } ${
                isActive
                  ? "bg-primary/10 border border-primary/20 text-emerald-500"
                  : "text-slate-400 hover:text-slate-200 hover:bg-accent/40"
              }`
            }
          >
            <item.icon className="h-4 w-4 shrink-0" />
            {!sidebarCollapsed && <span>{item.name}</span>}
          </NavLink>
        ))}
      </nav>

      {/* Footer Info */}
      <div className="p-4 border-t border-border bg-black/20 text-center font-mono">
        {sidebarCollapsed ? (
          <span className="text-[8px] text-slate-600">v1.0</span>
        ) : (
          <p className="text-[10px] text-slate-600">COMPILER CORE v1.0.0</p>
        )}
      </div>
    </aside>
  )
}
