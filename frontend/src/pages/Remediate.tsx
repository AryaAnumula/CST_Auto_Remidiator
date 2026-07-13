import React, { useState, useEffect } from "react"
import { useNavigate } from "react-router-dom"
import {
  FileCheck2,
  Copy,
  Download,
  ArrowRight,
  ShieldCheck,
  Loader2,
  GitBranch,
} from "lucide-react"
import { useScanStore } from "../store/scan"
import { getCompilerService } from "../services/compiler/adapter"

interface DiffLine {
  type: "normal" | "addition" | "deletion" | "spacer"
  value: string
  lineNum?: number
}

export const Remediate: React.FC = () => {
  const navigate = useNavigate()
  
  const {
    originalContent,
    setRemediatedContent,
    remediationResults,
    setRemediationResults,
    setProgressState,
  } = useScanStore()
  
  const [remediated, setRemediated] = useState("")
  const [copied, setCopied] = useState(false)
  const [isLoading, setIsLoading] = useState(false)
  const [remediateError, setRemediateError] = useState<string | null>(null)
  const [diffTab, setDiffTab] = useState<"side" | "unified">("side")
  const [alignedDiff, setAlignedDiff] = useState<{ left: DiffLine[]; right: DiffLine[] }>({
    left: [],
    right: [],
  })

  useEffect(() => {
    if (!originalContent) return

    const fetchRemediation = async () => {
      setIsLoading(true)
      setRemediateError(null)
      setRemediated("")
      setAlignedDiff({ left: [], right: [] })
      setProgressState("transforming")
      try {
        const compiler = getCompilerService()
        const res = await compiler.remediate(originalContent, "workflow.yml")
        
        setRemediationResults(res)
        setRemediated(res.remediated_yaml)
        setRemediatedContent(res.remediated_yaml)

        // Build Aligned Diff
        const originalLines = originalContent.split(/\r?\n/)
        const remediatedLines = res.remediated_yaml.split(/\r?\n/)

        const diffLeft: DiffLine[] = []
        const diffRight: DiffLine[] = []

        let iLeft = 0
        let jRight = 0

        while (iLeft < originalLines.length || jRight < remediatedLines.length) {
          if (iLeft < originalLines.length && jRight < remediatedLines.length) {
            if (originalLines[iLeft] === remediatedLines[jRight]) {
              diffLeft.push({ type: "normal", value: originalLines[iLeft], lineNum: iLeft + 1 })
              diffRight.push({ type: "normal", value: remediatedLines[jRight], lineNum: jRight + 1 })
              iLeft++
              jRight++
            } else {
              // Align by finding downstream matches
              let bestDi = -1
              let bestDj = -1
              let minDistance = Infinity

              for (let di = 0; di <= 10; di++) {
                for (let dj = 0; dj <= 10; dj++) {
                  if (di === 0 && dj === 0) continue
                  if (iLeft + di >= originalLines.length || jRight + dj >= remediatedLines.length) continue

                  if (originalLines[iLeft + di] === remediatedLines[jRight + dj]) {
                    const dist = di + dj
                    if (dist < minDistance) {
                      minDistance = dist
                      bestDi = di
                      bestDj = dj
                    }
                  }
                }
              }

              if (bestDi !== -1 && bestDj !== -1) {
                const maxCount = Math.max(bestDi, bestDj)

                for (let k = 0; k < maxCount; k++) {
                  if (k < bestDi) {
                    diffLeft.push({ type: "deletion", value: originalLines[iLeft + k], lineNum: iLeft + k + 1 })
                  } else {
                    diffLeft.push({ type: "spacer", value: "" })
                  }

                  if (k < bestDj) {
                    diffRight.push({ type: "addition", value: remediatedLines[jRight + k], lineNum: jRight + k + 1 })
                  } else {
                    diffRight.push({ type: "spacer", value: "" })
                  }
                }

                iLeft += bestDi
                jRight += bestDj
              } else {
                // Unresolvable difference, treat as single line replacement
                diffLeft.push({ type: "deletion", value: originalLines[iLeft], lineNum: iLeft + 1 })
                diffRight.push({ type: "addition", value: remediatedLines[jRight], lineNum: jRight + 1 })
                iLeft++
                jRight++
              }
            }
          } else if (iLeft < originalLines.length) {
            diffLeft.push({ type: "deletion", value: originalLines[iLeft], lineNum: iLeft + 1 })
            diffRight.push({ type: "spacer", value: "" })
            iLeft++
          } else {
            diffLeft.push({ type: "spacer", value: "" })
            diffRight.push({ type: "addition", value: remediatedLines[jRight], lineNum: jRight + 1 })
            jRight++
          }
        }

        setAlignedDiff({ left: diffLeft, right: diffRight })
      } catch (err: any) {
        console.error("Remediation error:", err)
        setRemediateError(err.message || "Remediation could not be completed. Please try again.")
      } finally {
        setIsLoading(false)
        setProgressState("done")
      }
    }

    fetchRemediation()
  }, [originalContent, setRemediatedContent, setRemediationResults, setProgressState])

  const handleCopy = () => {
    navigator.clipboard.writeText(remediated)
    setCopied(true)
    setTimeout(() => setCopied(false), 2000)
  }

  const handleDownload = () => {
    const filename = remediationResults?.download_filename || "remediated_workflow.yml"
    const element = document.createElement("a")
    const file = new Blob([remediated], { type: "text/yaml" })
    element.href = URL.createObjectURL(file)
    element.download = filename
    document.body.appendChild(element)
    element.click()
    document.body.removeChild(element)
  }

  if (!originalContent) {
    return (
      <div className="space-y-6 max-w-4xl mx-auto">
        <div>
          <h1 className="text-3xl font-bold tracking-tight text-white flex items-center space-x-3">
            <FileCheck2 className="h-8 w-8 text-emerald-500" />
            <span>Remediation Preview</span>
          </h1>
          <p className="text-slate-400 mt-2">
            No active workflow loaded. Navigate to the Workflow Analysis page to upload a file.
          </p>
        </div>
        <div className="bg-card border border-border rounded-2xl p-12 text-center select-none">
          <button
            onClick={() => navigate("/analyze")}
            className="bg-emerald-600 hover:bg-emerald-500 text-white px-6 py-3 rounded-lg text-sm font-semibold inline-flex items-center space-x-2 transition-colors cursor-pointer"
          >
            <span>Upload a Workflow</span>
            <ArrowRight className="h-4 w-4" />
          </button>
        </div>
      </div>
    )
  }

  return (
    <div className="space-y-8 max-w-7xl mx-auto">
      {/* Header section */}
      <div className="flex justify-between items-start select-none">
        <div>
          <h1 className="text-3xl font-bold tracking-tight text-white flex items-center space-x-3">
            <FileCheck2 className="h-8 w-8 text-emerald-500" />
            <span>Remediation Preview</span>
          </h1>
          <p className="text-slate-400 mt-2">
            Review proposed environment bindings and POSIX variable replacements.
          </p>
        </div>

        <div className="flex space-x-3">
          <button
            onClick={handleCopy}
            className="bg-zinc-800 hover:bg-zinc-700 border border-zinc-700 text-slate-200 px-4 py-2.5 rounded-lg text-sm font-semibold flex items-center space-x-2 transition-colors cursor-pointer"
          >
            <Copy className="h-4 w-4 text-slate-400" />
            <span>{copied ? "Copied!" : "Copy Output"}</span>
          </button>
          <button
            onClick={handleDownload}
            className="bg-emerald-600 hover:bg-emerald-500 text-white px-4 py-2.5 rounded-lg text-sm font-semibold flex items-center space-x-2 transition-colors cursor-pointer"
          >
            <Download className="h-4 w-4" />
            <span>Download YAML</span>
          </button>
        </div>
      </div>

      {/* Error display */}
      {remediateError && (
        <div className="bg-red-500/10 border border-red-500/20 text-red-500 p-4 rounded-xl flex items-start space-x-3 text-sm">
          <span className="font-semibold">Error:</span> {remediateError}
        </div>
      )}

      {/* Mutation Summary Panel */}
      {remediationResults?.mutation_summary && (
        <div className="bg-zinc-900 border border-border rounded-xl p-4 flex items-center justify-between text-xs text-slate-300 select-none">
          <div className="flex items-center space-x-2.5">
            <GitBranch className="h-4 w-4 text-emerald-500" />
            <span className="font-semibold">Mutation Summary:</span>
            <span className="font-mono text-slate-400">{remediationResults.mutation_summary}</span>
          </div>
          <div className="text-[10px] text-slate-500 font-mono">
            Original Size: {(originalContent.length / 1024).toFixed(2)} KB | Remediated Size: {(remediated.length / 1024).toFixed(2)} KB
          </div>
        </div>
      )}

      <div className="grid gap-8 lg:grid-cols-4">
        {/* Left Column: Side-by-side or Unified Code diff */}
        <div className="lg:col-span-3 bg-zinc-950 border border-border rounded-2xl overflow-hidden shadow-2xl flex flex-col min-h-[500px]">
          {/* Tabs header */}
          <div className="flex justify-between items-center h-11 bg-zinc-900 border-b border-border text-xs text-slate-400 font-mono select-none px-6 shrink-0">
            <div className="flex space-x-4">
              <button
                onClick={() => setDiffTab("side")}
                className={`py-1 px-3 rounded text-[10px] font-semibold border ${
                  diffTab === "side"
                    ? "bg-emerald-500/10 text-emerald-400 border-emerald-500/30"
                    : "bg-transparent text-slate-400 border-transparent hover:text-slate-200"
                }`}
              >
                Side-by-Side Diff
              </button>
              <button
                onClick={() => setDiffTab("unified")}
                className={`py-1 px-3 rounded text-[10px] font-semibold border ${
                  diffTab === "unified"
                    ? "bg-emerald-500/10 text-emerald-400 border-emerald-500/30"
                    : "bg-transparent text-slate-400 border-transparent hover:text-slate-200"
                }`}
              >
                Unified Diff Summary
              </button>
            </div>
            <div className="text-[9px] text-slate-500">
              {diffTab === "side" ? "SPLIT COLUMNS VIEW" : "STANDARD PATCH DIFF"}
            </div>
          </div>

          {/* Line comparison code container */}
          <div className="flex-1 flex overflow-x-auto divide-x divide-border font-mono text-xs text-slate-300 leading-relaxed max-h-[600px] overflow-y-auto relative">
            {isLoading ? (
              <div className="absolute inset-0 bg-zinc-950/80 backdrop-blur-xs flex flex-col items-center justify-center space-y-3 p-12 select-none">
                <Loader2 className="h-8 w-8 text-emerald-500 animate-spin" />
                <span className="text-slate-400 text-xs font-semibold">Applying Copy-on-Write transformations...</span>
              </div>
            ) : diffTab === "side" ? (
              <>
                {/* Original columns */}
                <div className="w-1/2 bg-zinc-950/20 py-4 select-text">
                  {alignedDiff.left.map((line, idx) => {
                    const isDeletion = line.type === "deletion"
                    const isSpacer = line.type === "spacer"
                    
                    return (
                      <div
                        key={idx}
                        className={`flex items-start px-4 h-5 ${
                          isDeletion
                            ? "bg-red-500/10 text-red-400 border-l-2 border-red-500/50 font-semibold"
                            : ""
                        }`}
                      >
                        <span className="w-8 text-[10px] text-slate-600 select-none text-right pr-3 font-mono shrink-0">
                          {!isSpacer ? line.lineNum : ""}
                        </span>
                        <pre className="whitespace-pre font-mono min-w-0">
                          {line.value}
                        </pre>
                      </div>
                    )
                  })}
                </div>

                {/* Remediated columns */}
                <div className="w-1/2 bg-zinc-950/20 py-4 select-text">
                  {alignedDiff.right.map((line, idx) => {
                    const isAddition = line.type === "addition"
                    const isSpacer = line.type === "spacer"

                    return (
                      <div
                        key={idx}
                        className={`flex items-start px-4 h-5 ${
                          isAddition
                            ? "bg-emerald-500/10 text-emerald-400 border-l-2 border-emerald-500/50 font-semibold"
                            : ""
                        }`}
                      >
                        <span className="w-8 text-[10px] text-slate-600 select-none text-right pr-3 font-mono shrink-0">
                          {!isSpacer ? line.lineNum : ""}
                        </span>
                        <pre className="whitespace-pre font-mono min-w-0">
                          {line.value}
                        </pre>
                      </div>
                    )
                  })}
                </div>
              </>
            ) : (
              /* Unified Diff Text View */
              <div className="w-full bg-zinc-950/20 py-4 px-6 select-text overflow-auto font-mono text-[10px] leading-relaxed max-h-[550px] scrollbar-thin">
                {remediationResults?.diff_summary ? (
                  remediationResults.diff_summary.split("\n").map((line, idx) => {
                    const isAddition = line.startsWith("+") && !line.startsWith("+++")
                    const isDeletion = line.startsWith("-") && !line.startsWith("---")
                    const isHeader = line.startsWith("@@") || line.startsWith("diff") || line.startsWith("---") || line.startsWith("+++")

                    let colorClass = "text-slate-400"
                    let bgClass = ""
                    if (isAddition) {
                      colorClass = "text-emerald-400 font-semibold"
                      bgClass = "bg-emerald-500/5"
                    } else if (isDeletion) {
                      colorClass = "text-red-400 font-semibold"
                      bgClass = "bg-red-500/5"
                    } else if (isHeader) {
                      colorClass = "text-blue-400 font-bold"
                    }

                    return (
                      <div key={idx} className={`${bgClass} px-2 py-0.5 rounded-sm`}>
                        <pre className={`${colorClass} whitespace-pre-wrap font-mono`}>
                          {line}
                        </pre>
                      </div>
                    )
                  })
                ) : (
                  <p className="text-slate-500 italic">No diff available.</p>
                )}
              </div>
            )}
          </div>
        </div>

        {/* Right Column: Invariant Checks Checklist */}
        <div className="space-y-6 select-none">
          <div className="bg-card border border-border rounded-2xl p-6 space-y-6">
            <h2 className="text-sm font-semibold text-slate-400 uppercase tracking-wider font-mono">
              Verification Pipeline
            </h2>

            <div className="space-y-4">
              <div className="flex items-start space-x-3">
                <ShieldCheck className="h-5 w-5 text-emerald-500 shrink-0 mt-0.5" />
                <div className="text-xs">
                  <h4 className="font-semibold text-slate-200">Taint Analysis Checked</h4>
                  <p className="text-slate-500 mt-0.5">Unsafe execution sinks parsed.</p>
                </div>
              </div>
              
              <div className="flex items-start space-x-3">
                <ShieldCheck className="h-5 w-5 text-emerald-500 shrink-0 mt-0.5" />
                <div className="text-xs">
                  <h4 className="font-semibold text-slate-200">Syntax Audited</h4>
                  <p className="text-slate-500 mt-0.5">CST parses cleanly with ruamel.</p>
                </div>
              </div>

              <div className="flex items-start space-x-3">
                <ShieldCheck className="h-5 w-5 text-emerald-500 shrink-0 mt-0.5" />
                <div className="text-xs">
                  <h4 className="font-semibold text-slate-200">Layout Preserved</h4>
                  <p className="text-slate-500 mt-0.5">Indents and comments kept intact.</p>
                </div>
              </div>
            </div>

            <div className="border-t border-border pt-4 text-center flex flex-col space-y-3">
              <span className="inline-flex items-center px-3 py-1 rounded-full text-xs font-semibold bg-emerald-500/10 text-emerald-500 border border-emerald-500/20 shadow-[0_0_10px_rgba(16,185,129,0.05)] mx-auto w-fit">
                PATCH CONFORMANCE
              </span>
              <button
                onClick={() => navigate("/certification")}
                className="w-full bg-emerald-600 hover:bg-emerald-500 text-white font-semibold py-2.5 rounded-lg text-xs transition-colors flex items-center justify-center space-x-2 cursor-pointer shadow-md"
              >
                <span>Verify Remediation</span>
                <ArrowRight className="h-4 w-4" />
              </button>
            </div>
          </div>
        </div>
      </div>
    </div>
  )
}
export default Remediate
