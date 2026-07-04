import React from "react"
import { QueryProvider } from "./providers/QueryProvider"
import { ThemeProvider } from "./providers/ThemeProvider"
import { RouterProvider } from "./providers/RouterProvider"
import { ErrorBoundary } from "./components/ErrorBoundary"

const App: React.FC = () => {
  return (
    <ErrorBoundary>
      <QueryProvider>
        <ThemeProvider>
          <RouterProvider />
        </ThemeProvider>
      </QueryProvider>
    </ErrorBoundary>
  )
}

export default App
