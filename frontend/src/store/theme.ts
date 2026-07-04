import { create } from "zustand"

interface ThemeState {
  theme: "light" | "dark"
  toggleTheme: () => void
  setTheme: (theme: "light" | "dark") => void
  initTheme: () => void
}

export const useThemeStore = create<ThemeState>((set, get) => ({
  theme: (localStorage.getItem("theme") as "light" | "dark") || "dark",
  toggleTheme: () => {
    const nextTheme = get().theme === "light" ? "dark" : "light"
    localStorage.setItem("theme", nextTheme)
    const root = window.document.documentElement
    root.classList.remove("light", "dark")
    root.classList.add(nextTheme)
    set({ theme: nextTheme })
  },
  setTheme: (theme) => {
    localStorage.setItem("theme", theme)
    const root = window.document.documentElement
    root.classList.remove("light", "dark")
    root.classList.add(theme)
    set({ theme })
  },
  initTheme: () => {
    const currentTheme = get().theme
    const root = window.document.documentElement
    root.classList.remove("light", "dark")
    root.classList.add(currentTheme)
  },
}))
