import { create } from "zustand"

interface SettingsState {
  autoVerify: boolean
  maxFileSize: number
  developerMode: boolean
  showCompilerLogs: boolean
  showStageTiming: boolean
  showJsonView: boolean
  showVerificationReport: boolean
  sidebarCollapsed: boolean
  setAutoVerify: (enabled: boolean) => void
  setMaxFileSize: (size: number) => void
  setDeveloperMode: (enabled: boolean) => void
  setShowCompilerLogs: (enabled: boolean) => void
  setShowStageTiming: (enabled: boolean) => void
  setShowJsonView: (enabled: boolean) => void
  setShowVerificationReport: (enabled: boolean) => void
  setSidebarCollapsed: (collapsed: boolean) => void
}

export const useSettingsStore = create<SettingsState>((set) => ({
  autoVerify: localStorage.getItem("autoVerify") !== "false",
  maxFileSize: Number(localStorage.getItem("maxFileSize")) || 2097152, // 2MB
  developerMode: localStorage.getItem("developerMode") === "true",
  showCompilerLogs: localStorage.getItem("showCompilerLogs") !== "false",
  showStageTiming: localStorage.getItem("showStageTiming") !== "false",
  showJsonView: localStorage.getItem("showJsonView") === "true",
  showVerificationReport: localStorage.getItem("showVerificationReport") !== "false",
  sidebarCollapsed: localStorage.getItem("sidebarCollapsed") === "true",
  setAutoVerify: (enabled) => {
    localStorage.setItem("autoVerify", String(enabled))
    set({ autoVerify: enabled })
  },
  setMaxFileSize: (size) => {
    localStorage.setItem("maxFileSize", String(size))
    set({ maxFileSize: size })
  },
  setDeveloperMode: (enabled) => {
    localStorage.setItem("developerMode", String(enabled))
    set({ developerMode: enabled })
  },
  setShowCompilerLogs: (enabled) => {
    localStorage.setItem("showCompilerLogs", String(enabled))
    set({ showCompilerLogs: enabled })
  },
  setShowStageTiming: (enabled) => {
    localStorage.setItem("showStageTiming", String(enabled))
    set({ showStageTiming: enabled })
  },
  setShowJsonView: (enabled) => {
    localStorage.setItem("showJsonView", String(enabled))
    set({ showJsonView: enabled })
  },
  setShowVerificationReport: (enabled) => {
    localStorage.setItem("showVerificationReport", String(enabled))
    set({ showVerificationReport: enabled })
  },
  setSidebarCollapsed: (collapsed) => {
    localStorage.setItem("sidebarCollapsed", String(collapsed))
    set({ sidebarCollapsed: collapsed })
  },
}))
