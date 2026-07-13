import React from "react"
import { Sun, Moon } from "lucide-react"
import { useThemeStore } from "../../store/theme"

export const Navbar: React.FC = () => {
  const { theme, toggleTheme } = useThemeStore()

  return (
    <header className="h-16 border-b border-border bg-background/50 backdrop-blur-md flex items-center justify-end px-8 select-none shrink-0">
      {/* Right control buttons */}
      <div className="flex items-center space-x-4">
        {/* Theme toggle */}
        <button
          onClick={toggleTheme}
          className="p-2 border border-border rounded-lg bg-accent/40 text-slate-400 hover:text-slate-200 transition-colors cursor-pointer"
          title={`Switch to ${theme === "light" ? "dark" : "light"} mode`}
        >
          {theme === "light" ? (
            <Moon className="h-4 w-4" />
          ) : (
            <Sun className="h-4 w-4" />
          )}
        </button>

        {/* Architect Profile Avatar */}
        <div className="flex items-center space-x-3 pl-3 border-l border-border">
          <div className="h-8 w-8 bg-zinc-800 border border-border rounded-full flex items-center justify-center text-xs font-semibold text-slate-300">
            A
          </div>
          <span className="text-xs font-medium text-slate-300">
            Compiler Engineer
          </span>
        </div>
      </div>
    </header>
  )
}
