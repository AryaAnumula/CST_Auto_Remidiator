import React from "react"
import { Outlet } from "react-router-dom"
import { Sidebar } from "./Sidebar"
import { Navbar } from "./Navbar"

export const Layout: React.FC = () => {
  const [isOffline, setIsOffline] = React.useState(!navigator.onLine)

  React.useEffect(() => {
    const handleOnline = () => setIsOffline(false)
    const handleOffline = () => setIsOffline(true)
    window.addEventListener("online", handleOnline)
    window.addEventListener("offline", handleOffline)
    return () => {
      window.removeEventListener("online", handleOnline)
      window.removeEventListener("offline", handleOffline)
    }
  }, [])

  return (
    <div className="flex h-screen w-screen overflow-hidden bg-background text-foreground">
      {/* Sidebar navigation panel */}
      <Sidebar />

      {/* Main layout content */}
      <div className="flex flex-col flex-1 h-full min-w-0">
        {/* Top Navigation Bar */}
        <Navbar />

        {isOffline && (
          <div className="bg-red-600/90 text-white px-6 py-2.5 text-xs font-semibold flex items-center justify-center shrink-0 space-x-2 select-none">
            <span>⚠️ You appear to be offline. Some features may be unavailable.</span>
          </div>
        )}

        {/* Sub-page view outlet */}
        <main className="flex-1 overflow-y-auto p-8 bg-zinc-950/20" role="main">
          <Outlet />
        </main>
      </div>
    </div>
  )
}
