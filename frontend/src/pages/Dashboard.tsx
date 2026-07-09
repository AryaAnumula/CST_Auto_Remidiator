import React from "react"
import { useNavigate } from "react-router-dom"
import { useScanStore } from "../store/scan"
import {
  Activity,
  FileText,
  CheckCircle,
  Play,
  ArrowRight,
} from "lucide-react"

export const Dashboard: React.FC = () => {
  const navigate = useNavigate()
  const { fileHistory, setOriginalContent } = useScanStore()

  const handleSelectHistory = (historyItem: { name: string; content: string }) => {
    setOriginalContent(historyItem.content)
    // Redirect to analysis page to start scan
    navigate("/analyze")
  }

  return (
    <div className="space-y-8 max-w-6xl mx-auto h-full flex flex-col">
      {/* Title */}
      <div className="shrink-0 select-none">
        <h1 className="text-3xl font-bold tracking-tight text-white flex items-center space-x-3">
          <Activity className="h-8 w-8 text-emerald-500" />
          <span>CST Auto-Remediator</span>
        </h1>
        <p className="text-slate-400 mt-2">
          Upload a GitHub Actions workflow to analyze, remediate, and verify command injection vulnerabilities.
        </p>
      </div>

      {/* Stats Grid */}
      <div className="grid gap-6 md:grid-cols-2 lg:grid-cols-3 select-none">
        {/* Recent Analyses Card */}
        <div className="bg-card border border-border rounded-xl p-6 shadow-sm flex flex-col justify-between">
          <div>
            <span className="text-[10px] text-slate-500 font-mono uppercase tracking-wider block">
              Recent Analyses
            </span>
            <p className="text-2xl font-bold mt-2 text-slate-200">
              {fileHistory.length}
            </p>
            <p className="text-xs text-slate-500 mt-1">
              Workflows analyzed in this session
            </p>
          </div>
          <div className="pt-4 border-t border-border/40 mt-4 flex items-center justify-between text-xs text-slate-500 font-mono">
            <span>Max Cache: 10 entries</span>
            <span>Local Storage</span>
          </div>
        </div>

        {/* Compiler Capabilities Card */}
        <div className="bg-card border border-border rounded-xl p-6 shadow-sm flex flex-col justify-between">
          <div>
            <span className="text-[10px] text-slate-500 font-mono uppercase tracking-wider block">
              Compiler Pipeline
            </span>
            <p className="text-xl font-bold mt-2 text-slate-200">
              8 Stages
            </p>
            <p className="text-xs text-slate-500 mt-1">
              Ingest → Parse → Analyze → Transform → Verify
            </p>
          </div>
          <div className="pt-4 border-t border-border/40 mt-4 flex items-center justify-between text-xs text-slate-500 font-mono">
            <span>Verification: Active</span>
            <span>Format: YAML</span>
          </div>
        </div>

        {/* Workflow Card */}
        <div className="bg-card border border-border rounded-xl p-6 shadow-sm flex flex-col justify-between">
          <div>
            <span className="text-[10px] text-slate-500 font-mono uppercase tracking-wider block">
              Workflow
            </span>
            <p className="text-xl font-bold mt-2 text-slate-200">
              Upload → Analyze → Remediate → Verify → Export
            </p>
          </div>
          <div className="pt-4 border-t border-border/40 mt-4 flex items-center justify-between text-xs text-slate-500 font-mono">
            <span>Deterministic CST</span>
            <span>Copy-on-Write</span>
          </div>
        </div>
      </div>

      <div className="grid gap-6 md:grid-cols-2 flex-1 min-h-0">
        {/* Left Card: Quick Start & Actions */}
        <div className="bg-card border border-border rounded-2xl p-6 flex flex-col justify-between select-none">
          <div className="space-y-4">
            <h2 className="text-sm font-semibold text-slate-400 uppercase tracking-wider font-mono">
              Quick Actions
            </h2>
            <p className="text-xs text-slate-500 leading-relaxed">
              Upload, drop or paste GHA workflow files directly. The compiler core maps variable identifiers, audits runner scopes, maps step environments, and performs Stage 8 verify comparisons.
            </p>

            <div className="space-y-2 pt-2 text-xs">
              <div className="flex items-center space-x-2.5 text-slate-300">
                <CheckCircle className="h-4 w-4 text-emerald-500 shrink-0" />
                <span>Deterministic concrete syntax tree parser</span>
              </div>
              <div className="flex items-center space-x-2.5 text-slate-300">
                <CheckCircle className="h-4 w-4 text-emerald-500 shrink-0" />
                <span>Taint path command injection analysis</span>
              </div>
              <div className="flex items-center space-x-2.5 text-slate-300">
                <CheckCircle className="h-4 w-4 text-emerald-500 shrink-0" />
                <span>Copy-on-Write CST modifications</span>
              </div>
              <div className="flex items-center space-x-2.5 text-slate-300">
                <CheckCircle className="h-4 w-4 text-emerald-500 shrink-0" />
                <span>Stage 8 Invariant validation suite (VER001 - VER012)</span>
              </div>
            </div>
          </div>

          <button
            onClick={() => navigate("/analyze")}
            className="w-full bg-emerald-600 hover:bg-emerald-500 text-white font-semibold py-3 rounded-lg text-sm transition-all flex items-center justify-center space-x-2 cursor-pointer shadow-[0_0_15px_rgba(16,185,129,0.15)]"
          >
            <span>Scan New Workflow</span>
            <Play className="h-4 w-4 fill-white" />
          </button>
        </div>

        {/* Right Card: File History List */}
        <div className="bg-card border border-border rounded-2xl p-6 flex flex-col min-h-0">
          <h2 className="text-sm font-semibold text-slate-400 uppercase tracking-wider font-mono shrink-0 mb-4 select-none">
            Recent Workflows ({fileHistory.length})
          </h2>

          <div className="flex-1 overflow-y-auto min-h-[200px] pr-1 space-y-2">
            {fileHistory.length === 0 ? (
              <div className="h-full flex flex-col items-center justify-center text-center text-xs text-slate-500 italic p-6 select-none">
                <FileText className="h-8 w-8 text-zinc-700 mb-2" />
                <p>No workflows analyzed yet.</p>
                <p className="text-[10px] text-zinc-600 mt-1">Uploaded workflows will appear here for quick re-analysis.</p>
              </div>
            ) : (
              fileHistory.map((item, idx) => (
                <div
                  key={idx}
                  onClick={() => handleSelectHistory(item)}
                  className="bg-zinc-950/60 hover:bg-accent/20 border border-border/40 hover:border-zinc-700 p-3 rounded-xl flex items-center justify-between cursor-pointer transition-all select-none"
                >
                  <div className="flex items-center space-x-3 min-w-0">
                    <FileText className="h-4 w-4 text-emerald-400 shrink-0" />
                    <div className="min-w-0">
                      <span className="text-xs font-semibold text-slate-200 block truncate">
                        {item.name}
                      </span>
                      <span className="text-[9px] text-slate-500 font-mono">
                        Loaded at {item.timestamp}
                      </span>
                    </div>
                  </div>
                  <ArrowRight className="h-3.5 w-3.5 text-slate-600 shrink-0" />
                </div>
              ))
            )}
          </div>
        </div>
      </div>
    </div>
  )
}
export default Dashboard
