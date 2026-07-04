import React, { useEffect, useRef, useState } from "react"
import { useNavigate } from "react-router-dom"
import {
  Loader2,
  CheckCircle2,
  XCircle,
  AlertOctagon,
  HelpCircle,
  ArrowRight,
  ChevronDown,
  ChevronUp,
  Terminal as ConsoleIcon,
} from "lucide-react"
import { usePipelineStore } from "../store/pipeline"
import { useScanStore } from "../store/scan"
import { useSettingsStore } from "../store/settings"


export const Pipeline: React.FC = () => {
  const navigate = useNavigate()
  const { stages, isComplete, logs, metrics, decision } = usePipelineStore()
  const originalContent = useScanStore((state) => state.originalContent)
  const { developerMode, showCompilerLogs, showStageTiming } = useSettingsStore()
  const logEndRef = useRef<HTMLDivElement>(null)

  // Track expanded stages for inspection
  const [expandedStages, setExpandedStages] = useState<Record<number, boolean>>({})

  // Auto-scroll console to bottom
  useEffect(() => {
    logEndRef.current?.scrollIntoView({ behavior: "smooth" })
  }, [logs])

  const toggleStageExpand = (id: number) => {
    setExpandedStages((prev) => ({ ...prev, [id]: !prev[id] }))
  }

  // Helper to determine status color tags
  const getStatusBadge = (status: string) => {
    switch (status) {
      case "COMPLETED":
        return "bg-emerald-500/10 text-emerald-500 border-emerald-500/20"
      case "RUNNING":
        return "bg-teal-500/10 text-teal-400 border-teal-500/20 animate-pulse"
      case "SKIPPED":
        return "bg-amber-500/10 text-amber-500 border-amber-500/20"
      case "BLOCKED":
        return "bg-red-500/10 text-red-500 border-red-500/20"
      case "FAILED":
        return "bg-red-500/20 text-red-400 border-red-500/30"
      default:
        return "bg-zinc-800 text-slate-500 border-zinc-700"
    }
  }

  return (
    <div className="space-y-8 max-w-6xl mx-auto h-full flex flex-col">
      {/* Header section */}
      <div className="flex justify-between items-start shrink-0 select-none">
        <div>
          <h1 className="text-3xl font-bold tracking-tight text-white flex items-center space-x-3">
            <ConsoleIcon className="h-8 w-8 text-emerald-500" />
            <span>Compiler Pipeline Workspace</span>
          </h1>
          <p className="text-slate-400 mt-2">
            Independent stage tracer and execution log debugger for Stages 1–8.
          </p>
        </div>

        {isComplete && (
          <div className="flex space-x-3">
            <button
              onClick={() => navigate("/analyze")}
              className="bg-zinc-800 hover:bg-zinc-700 border border-zinc-700 text-slate-200 px-4 py-2.5 rounded-lg text-sm font-semibold transition-colors cursor-pointer"
            >
              Back to Scan Workspace
            </button>
            {metrics.mutationsPlanned > 0 && (
              <button
                onClick={() => navigate("/remediate")}
                className="bg-emerald-600 hover:bg-emerald-500 text-white px-5 py-2.5 rounded-lg text-sm font-semibold flex items-center space-x-2 transition-all cursor-pointer shadow-[0_0_15px_rgba(16,185,129,0.15)]"
              >
                <span>Review Remediation Patch</span>
                <ArrowRight className="h-4 w-4" />
              </button>
            )}
          </div>
        )}
      </div>

      {/* Compiler Decision Info */}
      {isComplete && decision && (
        <div className="bg-zinc-900/60 border border-border rounded-2xl p-5 select-none shrink-0">
          <h3 className="text-xs font-semibold text-slate-400 uppercase tracking-wider font-mono">
            Final Compiler Decision
          </h3>
          <div className="grid grid-cols-2 md:grid-cols-4 gap-4 mt-3 text-xs font-mono">
            <div className="bg-zinc-950/80 p-3 border border-border/40 rounded-lg">
              <span className="text-[9px] text-slate-500 block">SYNTAX STATE</span>
              <span className={`text-xs font-bold mt-1 block ${decision.syntaxState === "VALID" ? "text-emerald-500" : "text-red-500"}`}>
                {decision.syntaxState}
              </span>
            </div>
            <div className="bg-zinc-950/80 p-3 border border-border/40 rounded-lg">
              <span className="text-[9px] text-slate-500 block">ANALYSIS STATE</span>
              <span className={`text-xs font-bold mt-1 block ${
                decision.analysisState === "SAFE" ? "text-emerald-500" : decision.analysisState === "BAILOUT" ? "text-amber-500" : "text-blue-500 animate-pulse"
              }`}>
                {decision.analysisState}
              </span>
            </div>
            <div className="bg-zinc-950/80 p-3 border border-border/40 rounded-lg">
              <span className="text-[9px] text-slate-500 block">TRANSFORMATION STATE</span>
              <span className={`text-xs font-bold mt-1 block ${
                decision.transformationState === "MUTATIONS_PLANNED" ? "text-emerald-500" : "text-slate-400"
              }`}>
                {decision.transformationState}
              </span>
            </div>
            <div className="bg-zinc-950/80 p-3 border border-border/40 rounded-lg">
              <span className="text-[9px] text-slate-500 block">VERIFICATION STATE</span>
              <span className={`text-xs font-bold mt-1 block ${
                decision.verificationState === "CERTIFIED" || decision.verificationState === "VERIFIED" ? "text-emerald-500" : "text-slate-400"
              }`}>
                {decision.verificationState}
              </span>
            </div>
          </div>
          {decision.reason && (
            <div className="mt-3 text-[10px] text-amber-500 bg-amber-500/10 border border-amber-500/20 p-2.5 rounded-lg">
              <strong>Compiler Gating Reason:</strong> {decision.reason}
            </div>
          )}
        </div>
      )}

      {/* Compiler Panels */}
      <div className="flex-grow min-h-0 flex gap-6 overflow-hidden">
        {/* Left Pane: Stage Cards List */}
        <div className="w-2/3 overflow-y-auto pr-2 space-y-4 select-none">
          <div className="relative pl-8 space-y-6 before:absolute before:left-[11px] before:top-2 before:bottom-2 before:w-[2px] before:bg-zinc-800">
            {stages.map((stage) => {
              const isExpanded = expandedStages[stage.stage]
              const hasLogs = stage.logs && stage.logs.length > 0
              const isBailout = stage.reason && stage.reason !== "CERTIFIED" && stage.reason !== "MUTATIONS_PLANNED"

              const stageDescriptions: Record<number, string> = {
                1: "Safe raw ingestion and YAML parsing (Stage 1)",
                2: "Scaffold lossless Concrete Syntax Tree (Stage 2)",
                3: "Parse CST nodes to GHA step concepts (Stage 3)",
                4: "Determine positions, env scopes, and shells (Stage 4)",
                5: "Determine taint paths and sink vulnerabilities (Stage 5)",
                6: "Resolve collisions and map variable replacements (Stage 6)",
                7: "Rebuild CST via Copy-on-Write and serialize (Stage 7)",
                8: "Validate output syntax, semantics, and format (Stage 8)",
              }

              return (
                <div
                  key={stage.stage}
                  className={`bg-card border rounded-xl transition-all ${
                    stage.status === "RUNNING"
                      ? "border-teal-500/50 shadow-[0_0_15px_rgba(20,184,166,0.05)]"
                      : stage.status === "FAILED" || stage.status === "BLOCKED"
                      ? "border-red-500/50"
                      : "border-border"
                  }`}
                >
                  {/* Header section */}
                  <div
                    onClick={() => hasLogs && toggleStageExpand(stage.stage)}
                    className={`p-4 flex items-center justify-between ${
                      hasLogs ? "cursor-pointer hover:bg-accent/10" : ""
                    }`}
                  >
                    <div className="flex items-center space-x-4">
                      {/* Status Icons */}
                      <div className="shrink-0">
                        {stage.status === "COMPLETED" ? (
                          <CheckCircle2 className="h-5 w-5 text-emerald-500" />
                        ) : stage.status === "FAILED" ? (
                          <XCircle className="h-5 w-5 text-red-500" />
                        ) : stage.status === "BLOCKED" ? (
                          <AlertOctagon className="h-5 w-5 text-red-400" />
                        ) : stage.status === "RUNNING" ? (
                          <Loader2 className="h-5 w-5 text-teal-400 animate-spin" />
                        ) : stage.status === "SKIPPED" ? (
                          <CheckCircle2 className="h-5 w-5 text-amber-500" />
                        ) : (
                          <HelpCircle className="h-5 w-5 text-slate-600" />
                        )}
                      </div>

                      <div>
                        <h3 className="text-sm font-semibold text-slate-200">
                          Stage {stage.stage}: {stage.name}
                        </h3>
                        <p className="text-xs text-slate-500 mt-0.5">
                          {stageDescriptions[stage.stage] || ""}
                        </p>
                      </div>
                    </div>

                    <div className="flex items-center space-x-4">
                      {/* Duration badge */}
                      {stage.status === "COMPLETED" && (!developerMode || showStageTiming) && (
                        <span className="text-[10px] text-slate-400 font-mono">
                          {stage.duration_ms.toFixed(1)}ms
                        </span>
                      )}

                      {/* Status badge */}
                      <span
                        className={`px-2 py-0.5 rounded-full text-[9px] font-semibold border ${getStatusBadge(
                          stage.status
                        )}`}
                      >
                        {stage.status}
                      </span>

                      {/* Expand icon */}
                      {hasLogs && (
                        <div className="text-slate-500 hover:text-slate-300">
                          {isExpanded ? (
                            <ChevronUp className="h-4 w-4" />
                          ) : (
                            <ChevronDown className="h-4 w-4" />
                          )}
                        </div>
                      )}
                    </div>
                  </div>

                  {/* Expanded Stage Logs details */}
                  {isExpanded && hasLogs && stage.logs && (
                    <div className="px-6 pb-4 pt-2 border-t border-border/40 bg-zinc-950/40 font-mono text-[10px] text-slate-400 space-y-1">
                      {stage.logs.map((log, index) => (
                        <div key={index} className="leading-relaxed">
                          &gt; {log}
                        </div>
                      ))}
                      {isBailout && (
                        <div className="mt-2 p-2 bg-red-500/5 border border-red-500/10 rounded text-red-400 text-[10px]">
                          <strong>Gating Reason Code:</strong> {stage.reason}
                        </div>
                      )}
                    </div>
                  )}
                </div>
              )
            })}
          </div>
        </div>

        {/* Right Pane: Stats & Console view */}
        <div className="w-1/3 flex flex-col gap-6 min-h-0">
          {/* Metrics summary */}
          <div className="bg-card border border-border rounded-xl p-5 space-y-4 shrink-0 select-none">
            <h2 className="text-xs font-semibold text-slate-400 uppercase tracking-wider font-mono">
              Compiler Stats
            </h2>

            <div className="grid grid-cols-2 gap-3 font-mono text-xs">
              <div className="bg-zinc-950/40 p-3 border border-border/40 rounded-lg">
                <span className="text-[9px] text-slate-500 block">AST LINES</span>
                <span className="text-sm font-bold text-white mt-1 block">
                  {originalContent ? metrics.linesParsed.toLocaleString() : "--"}
                </span>
              </div>
              <div className="bg-zinc-950/40 p-3 border border-border/40 rounded-lg">
                <span className="text-[9px] text-slate-500 block">STEPS</span>
                <span className="text-sm font-bold text-white mt-1 block">
                  {originalContent ? metrics.stepsFound : "--"}
                </span>
              </div>
              <div className="bg-zinc-950/40 p-3 border border-border/40 rounded-lg">
                <span className="text-[9px] text-slate-500 block">EXPRESSIONS</span>
                <span className="text-sm font-bold text-white mt-1 block">
                  {originalContent ? metrics.expressionsFound : "--"}
                </span>
              </div>
              <div className="bg-zinc-950/40 p-3 border border-border/40 rounded-lg">
                <span className="text-[9px] text-slate-500 block">UNTRUSTED</span>
                <span
                  className={`text-sm font-bold mt-1 block ${
                    metrics.untrustedFound > 0 ? "text-amber-500 animate-pulse" : "text-white"
                  }`}
                >
                  {originalContent ? metrics.untrustedFound : "--"}
                </span>
              </div>
            </div>

            {originalContent && (
              <div className="pt-2 border-t border-border/40 flex justify-between text-[10px] text-slate-500 font-mono">
                <span>Compilation: {metrics.compilationTimeMs.toFixed(1)}ms</span>
                <span>Verification: {metrics.verificationTimeMs.toFixed(1)}ms</span>
              </div>
            )}
          </div>

          {/* Structured Console */}
          {(!developerMode || showCompilerLogs) && (
            <div className="flex-1 bg-zinc-950 border border-border rounded-xl flex flex-col min-h-0 shadow-inner">
              <div className="h-10 bg-zinc-900 border-b border-border flex items-center justify-between px-4 select-none shrink-0">
                <span className="text-xs text-slate-400 font-mono">Trace Console Log</span>
                <span className="text-[9px] text-slate-500 font-mono">PAGER=cat</span>
              </div>

              <div className="flex-grow p-4 overflow-y-auto font-mono text-[10px] text-slate-300 space-y-2 selection:bg-emerald-500/30">
                {logs.length === 0 ? (
                  <p className="text-slate-500 italic">No compile session active...</p>
                ) : (
                  logs.map((log, index) => {
                    const isSuccess = log.includes("[SUCCESS]")
                    const isWarn = log.includes("[WARN]")
                    const isError = log.includes("[ERROR]")
                    const isInfo = log.includes("[INFO]")

                    let colorClass = "text-slate-300"
                    if (isSuccess) colorClass = "text-emerald-400 font-bold"
                    else if (isWarn) colorClass = "text-amber-500 font-bold"
                    else if (isError) colorClass = "text-red-500 font-bold"
                    else if (isInfo) colorClass = "text-slate-500"

                    return (
                      <div key={index} className={`${colorClass} leading-relaxed`}>
                        {log}
                      </div>
                    )
                  })
                )}
                <div ref={logEndRef} />
              </div>
            </div>
          )}
        </div>
      </div>

    </div>
  )
}
export default Pipeline
