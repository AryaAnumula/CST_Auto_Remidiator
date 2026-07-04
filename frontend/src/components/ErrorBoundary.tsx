import { Component } from "react"
import type { ErrorInfo, ReactNode } from "react"
import { ShieldAlert } from "lucide-react"

interface Props {
  children?: ReactNode
}

interface State {
  hasError: boolean
  error: Error | null
}

export class ErrorBoundary extends Component<Props, State> {
  public override state: State = {
    hasError: false,
    error: null,
  }

  public static getDerivedStateFromError(error: Error): State {
    return { hasError: true, error }
  }

  public override componentDidCatch(error: Error, errorInfo: ErrorInfo) {
    console.error("ErrorBoundary caught an untrapped exception:", error, errorInfo)
  }

  public override render() {
    if (this.state.hasError) {
      return (
        <div className="flex h-screen w-screen flex-col items-center justify-center bg-zinc-950 p-6 text-center select-none text-white font-sans">
          <div className="bg-red-500/10 border border-red-500/20 text-red-500 p-4 rounded-full mb-4">
            <ShieldAlert className="h-12 w-12" />
          </div>
          <h1 className="text-2xl font-bold tracking-tight">
            Compiler Dashboard Crashed
          </h1>
          <p className="text-sm text-slate-400 mt-2 max-w-md">
            The frontend interface encountered an untrapped runtime exception.
            Try reloading the page, or review console errors for details.
          </p>
          {this.state.error && (
            <pre className="mt-4 p-4 bg-zinc-900 border border-zinc-800 text-red-400 rounded-lg text-xs font-mono text-left max-w-lg overflow-x-auto w-full">
              {this.state.error.toString()}
            </pre>
          )}
          <button
            onClick={() => window.location.reload()}
            className="mt-6 px-6 py-2 bg-zinc-800 hover:bg-zinc-700 border border-zinc-700 text-sm font-medium rounded-lg transition-colors cursor-pointer"
          >
            Reload Interface
          </button>
        </div>
      )
    }

    return this.props.children
  }
}
export default ErrorBoundary
