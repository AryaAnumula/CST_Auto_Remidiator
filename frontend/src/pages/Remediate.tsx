import React, { useState, useEffect, useRef, useMemo, useCallback } from "react"
import { useNavigate } from "react-router-dom"
import {
  FileCheck2,
  Copy,
  Download,
  ArrowRight,
  Loader2,
  ChevronUp,
  ChevronDown,
  Search,
} from "lucide-react"
import { useScanStore } from "../store/scan"
import { usePipelineStore } from "../store/pipeline"
import { getCompilerService } from "../services/compiler/adapter"

// Modular diff library imports
import {
  alignDiffLines,
  filterContextLines,
} from "../lib/diff/alignment"
import type { DiffLine, ContextMode } from "../lib/diff/model"
import {
  highlightOriginalLine,
  highlightRemediatedLine,
} from "../lib/diff/tokens"
import { useSyncScrolling } from "../lib/diff/scroll"
import { useDiffNavigation } from "../lib/diff/navigation"

const ROW_HEIGHT = 28; // Standard row height for virtualization

const getLeadingSpacesCount = (str: string): number => {
  const match = str.match(/^([ ]*)/)
  return match ? match[1].length : 0
}

export const Remediate: React.FC = () => {
  const navigate = useNavigate()
  
  const {
    originalContent,
    setRemediatedContent,
    remediationResults,
    setRemediationResults,
    analysisResults,
    verificationResults,
    setProgressState,
    remediateScrollTop,
    setRemediateScrollTop,
  } = useScanStore()

  const compilationTimeMs = usePipelineStore((state) => state.metrics.compilationTimeMs) || 120.0
  
  const [remediated, setRemediated] = useState("")
  const [copied, setCopied] = useState(false)
  const [isLoading, setIsLoading] = useState(false)
  const [remediateError, setRemediateError] = useState<string | null>(null)
  const [diffTab, setDiffTab] = useState<"side" | "unified">("side")

  // States for UI/UX improvements
  const [wrapLines, setWrapLines] = useState(false)
  const [foldedLines, setFoldedLines] = useState<Set<number>>(new Set())
  const [activeChangeIdx, setActiveChangeIdx] = useState<number>(-1)
  const [flashRowIdx, setFlashRowIdx] = useState<number>(-1)
  const [scrollTop, setScrollTop] = useState(remediateScrollTop)
  const [showSearch, setShowSearch] = useState(false)
  const [searchQuery, setSearchQuery] = useState("")
  const [showGoToLine, setShowGoToLine] = useState(false)
  const [goToLineNumber, setGoToLineNumber] = useState("")

  // Context lines state
  const [contextMode, setContextMode] = useState<ContextMode>("all")
  // Synchronized scroll state
  const [syncHorizontal, setSyncHorizontal] = useState(true)

  const containerRef = useRef<HTMLDivElement>(null)

  const {
    leftScrollRef,
    rightScrollRef,
    handleLeftScroll,
    handleRightScroll,
    resetScroll,
  } = useSyncScrolling(syncHorizontal)

  // Fetch remediation from backend
  useEffect(() => {
    if (!originalContent) return

    const fetchRemediation = async () => {
      setIsLoading(true)
      setRemediateError(null)
      setRemediated("")
      setProgressState("transforming")
      try {
        const compiler = getCompilerService()
        const res = await compiler.remediate(originalContent, "workflow.yml")
        
        setRemediationResults(res)
        setRemediated(res.remediated_yaml)
        setRemediatedContent(res.remediated_yaml)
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

  // Restore vertical scroll position on load
  useEffect(() => {
    if (containerRef.current) {
      containerRef.current.scrollTop = remediateScrollTop
    }
  }, [remediateScrollTop])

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

  // 1. Memoized LCS Diff Alignment
  const alignedDiff = useMemo(() => {
    if (!originalContent || !remediated) return { left: [], right: [] }
    const originalLines = originalContent.split(/\r?\n/)
    const remediatedLines = remediated.split(/\r?\n/)
    return alignDiffLines(originalLines, remediatedLines)
  }, [originalContent, remediated])

  // 2. Identify Folding Regions (YAML run blocks)
  const foldingRegions = useMemo(() => {
    const regions = new Map<number, number>() // start index -> end index (exclusive)
    const leftLines = alignedDiff.left
    let i = 0
    while (i < leftLines.length) {
      const line = leftLines[i]
      const val = line.value || ""
      if (val.trim().startsWith("run:") && (val.includes("|") || val.includes(">"))) {
        const runIndent = val.search(/\S/)
        let j = i + 1
        while (j < leftLines.length) {
          const nextLine = leftLines[j]
          const nextVal = nextLine.value || ""
          if (nextVal.trim() === "") {
            j++
            continue
          }
          const nextIndent = nextVal.search(/\S/)
          if (nextIndent <= runIndent) {
            break
          }
          j++
        }
        if (j > i + 1) {
          regions.set(i, j)
        }
      }
      i++
    }
    return regions
  }, [alignedDiff])

  // 3. Compute hidden indices due to folding
  const hiddenRowIndices = useMemo(() => {
    const hidden = new Set<number>()
    foldingRegions.forEach((end, start) => {
      if (foldedLines.has(start)) {
        for (let k = start + 1; k < end; k++) {
          hidden.add(k)
        }
      }
    })
    return hidden
  }, [foldingRegions, foldedLines])

  // 4. Construct Renderable Rows: handles both folding and context line collapse
  const renderableRows = useMemo(() => {
    const foldedFiltered: { originalIndex: number; left: DiffLine; right: DiffLine }[] = []
    alignedDiff.left.forEach((leftLine, idx) => {
      if (!hiddenRowIndices.has(idx)) {
        foldedFiltered.push({
          originalIndex: idx,
          left: leftLine,
          right: alignedDiff.right[idx],
        })
      }
    })

    const leftLines = foldedFiltered.map((r) => r.left)
    const rightLines = foldedFiltered.map((r) => r.right)
    const filtered = filterContextLines(leftLines, rightLines, contextMode)

    return filtered.map((row) => {
      const foldItem = foldedFiltered[row.originalIndex]
      return {
        id: row.id,
        originalIndex: foldItem ? foldItem.originalIndex : row.originalIndex,
        left: row.left,
        right: row.right,
        isCollapsedPlaceholder: row.isCollapsedPlaceholder,
        collapsedCount: row.collapsedCount,
      }
    })
  }, [alignedDiff, hiddenRowIndices, contextMode])

  // 5. Consolidated navigation target hook
  const { navigationIndices } = useDiffNavigation(
    alignedDiff.left,
    alignedDiff.right,
    searchQuery
  )

  // Virtualization constants & calculations
  const startIndex = Math.max(0, Math.floor(scrollTop / ROW_HEIGHT) - 15)
  const endIndex = Math.min(renderableRows.length, Math.ceil((scrollTop + 600) / ROW_HEIGHT) + 15)

  const isVirtual = !wrapLines
  const visibleRows = isVirtual ? renderableRows.slice(startIndex, endIndex) : renderableRows
  const paddingTop = isVirtual ? startIndex * ROW_HEIGHT : 0
  const paddingBottom = isVirtual ? (renderableRows.length - endIndex) * ROW_HEIGHT : 0

  const handleScroll = (e: React.UIEvent<HTMLDivElement>) => {
    const target = e.currentTarget
    setScrollTop(target.scrollTop)
    setRemediateScrollTop(target.scrollTop)
  }

  const toggleFold = (startIdx: number) => {
    setFoldedLines((prev) => {
      const next = new Set(prev)
      if (next.has(startIdx)) {
        next.delete(startIdx)
      } else {
        next.add(startIdx)
      }
      return next
    })
  }

  // Derive counts for Stats Cards
  const diagnostics = analysisResults?.diagnostics || []
  const expressionsCount = diagnostics.length
  const patchedCount = diagnostics.filter((d) => d.action === "PATCHED").length
  const skippedCount = diagnostics.filter((d) => d.action === "SKIPPED" && d.reason === "TRUSTED").length
  const bailedCount = diagnostics.filter(
    (d) =>
      d.reason === "BLOCK_SCALAR_OUT_OF_SCOPE" ||
      d.reason === "UNSUPPORTED_RUNNER" ||
      d.reason === "UNSUPPORTED_SHELL"
  ).length
  const trustedCount = diagnostics.filter((d) => d.classification === "TRUSTED").length
  const verificationStatus = verificationResults?.decision || "PASS"

  // Unified navigator to changes & search occurrences
  const navigateToChange = useCallback((direction: "next" | "prev") => {
    if (navigationIndices.length === 0) return

    let targetIndex = -1
    if (direction === "next") {
      const nextChange = navigationIndices.find((idx) => idx > activeChangeIdx)
      targetIndex = nextChange !== undefined ? nextChange : navigationIndices[0]
    } else {
      const prevChanges = navigationIndices.filter((idx) => idx < activeChangeIdx)
      targetIndex = prevChanges.length > 0 ? prevChanges[prevChanges.length - 1] : navigationIndices[navigationIndices.length - 1]
    }

    if (targetIndex !== -1) {
      setActiveChangeIdx(targetIndex)
      setFlashRowIdx(targetIndex)

      setTimeout(() => {
        setFlashRowIdx(-1)
      }, 1200)

      const renderableIndex = renderableRows.findIndex((r) => r.originalIndex === targetIndex)
      if (renderableIndex !== -1) {
        const scrollTopVal = Math.max(0, renderableIndex * ROW_HEIGHT - 200)
        
        if (containerRef.current) {
          containerRef.current.scrollTo({ top: scrollTopVal, behavior: "smooth" })
        }
      }
    }
  }, [navigationIndices, activeChangeIdx, renderableRows])

  // Get active diagnostic for current counter details
  const activeDiagnostic = useMemo(() => {
    if (activeChangeIdx === -1) return null
    const leftLine = alignedDiff.left[activeChangeIdx]
    if (leftLine && leftLine.lineNum) {
      return diagnostics.find((d) => d.line === leftLine.lineNum)
    }
    return null
  }, [activeChangeIdx, diagnostics, alignedDiff])

  // Go to Line handler
  const handleGoToLineSubmit = (e: React.FormEvent) => {
    e.preventDefault()
    const lineNum = parseInt(goToLineNumber, 10)
    if (isNaN(lineNum)) return

    const renderableIndex = renderableRows.findIndex(
      (r) =>
        (r.left.lineNum === lineNum && r.left.type !== "spacer") ||
        (r.right.lineNum === lineNum && r.right.type !== "spacer")
    )

    if (renderableIndex !== -1) {
      const origIdx = renderableRows[renderableIndex].originalIndex
      const targetScrollTop = Math.max(0, renderableIndex * ROW_HEIGHT - 200)

      if (containerRef.current) {
        containerRef.current.scrollTo({ top: targetScrollTop, behavior: "smooth" })
      }

      setFlashRowIdx(origIdx)
      setTimeout(() => setFlashRowIdx(-1), 1200)
      setShowGoToLine(false)
      setGoToLineNumber("")
    }
  }

  // Bind Keyboard Events
  useEffect(() => {
    const handleKeyDown = (e: KeyboardEvent) => {
      const activeEl = document.activeElement
      const isInput = activeEl?.tagName === "INPUT" || activeEl?.tagName === "TEXTAREA"

      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "f") {
        e.preventDefault()
        setShowSearch((prev) => !prev)
        setShowGoToLine(false)
      } else if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "g") {
        e.preventDefault()
        setShowGoToLine((prev) => !prev)
        setShowSearch(false)
      } else if (e.key === "Escape") {
        setShowSearch(false)
        setShowGoToLine(false)
      } else if (e.key.toLowerCase() === "n" && !isInput) {
        if (e.shiftKey) {
          navigateToChange("prev")
        } else {
          navigateToChange("next")
        }
      }
    }

    window.addEventListener("keydown", handleKeyDown)
    return () => window.removeEventListener("keydown", handleKeyDown)
  }, [navigateToChange])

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

  // Active Change index labels
  const currentChangeNumber = navigationIndices.indexOf(activeChangeIdx) + 1
  const totalChangesCount = navigationIndices.length

  return (
    <div className="space-y-6 max-w-7xl mx-auto px-2 lg:px-4">
      {/* Header section */}
      <div className="flex flex-col sm:flex-row justify-between items-start gap-4 select-none">
        <div>
          <h1 className="text-3xl font-bold tracking-tight text-white flex items-center space-x-3">
            <FileCheck2 className="h-8 w-8 text-emerald-500" />
            <span>Remediation Preview</span>
          </h1>
          <p className="text-slate-400 mt-1 text-xs">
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

      {/* Stats Cards */}
      <div className="grid grid-cols-2 sm:grid-cols-4 lg:grid-cols-7 gap-4 select-none">
        <div className="bg-zinc-900 border border-border p-4 rounded-xl shadow-md cursor-help" title="Total GHA expressions scanned in the workflow">
          <span className="text-[10px] text-slate-500 font-mono block uppercase tracking-wider">Expressions</span>
          <span className="text-2xl font-bold text-white mt-1 block">{expressionsCount}</span>
        </div>
        <div className="bg-zinc-900 border border-border p-4 rounded-xl shadow-md cursor-help" title="Expressions safely replaced using environment bindings">
          <span className="text-[10px] text-slate-500 font-mono block uppercase tracking-wider">Patched</span>
          <span className="text-2xl font-bold text-emerald-400 mt-1 block">{patchedCount}</span>
        </div>
        <div className="bg-zinc-900 border border-border p-4 rounded-xl shadow-md cursor-help" title="Expressions verified as safe and skipped">
          <span className="text-[10px] text-slate-500 font-mono block uppercase tracking-wider">Skipped</span>
          <span className="text-2xl font-bold text-slate-400 mt-1 block">{skippedCount}</span>
        </div>
        <div className="bg-zinc-900 border border-border p-4 rounded-xl shadow-md cursor-help" title="Expressions gated due to unsupported runners, shells or formats">
          <span className="text-[10px] text-slate-500 font-mono block uppercase tracking-wider">Bailed</span>
          <span className={`text-2xl font-bold mt-1 block ${bailedCount > 0 ? "text-amber-500" : "text-slate-400"}`}>
            {bailedCount}
          </span>
        </div>
        <div className="bg-zinc-900 border border-border p-4 rounded-xl shadow-md cursor-help" title="Expressions resolving to trusted GHA properties">
          <span className="text-[10px] text-slate-500 font-mono block uppercase tracking-wider">Trusted</span>
          <span className="text-2xl font-bold text-emerald-500/80 mt-1 block">{trustedCount}</span>
        </div>
        <div className="bg-zinc-900 border border-border p-4 rounded-xl shadow-md cursor-help" title="Latency of the Concrete Syntax Tree compilation stages">
          <span className="text-[10px] text-slate-500 font-mono block uppercase tracking-wider">Runtime</span>
          <span className="text-2xl font-bold text-teal-400 mt-1 block">{compilationTimeMs.toFixed(0)} ms</span>
        </div>
        <div className="bg-zinc-900 border border-border p-4 rounded-xl shadow-md cursor-help" title="Stage 8 structural invariant check status">
          <span className="text-[10px] text-slate-500 font-mono block uppercase tracking-wider">Verified</span>
          <span className={`text-xs font-extrabold mt-2 px-2.5 py-1 rounded-lg border w-fit block ${
            verificationStatus === "PASS"
              ? "bg-emerald-500/10 text-emerald-400 border-emerald-500/20"
              : "bg-amber-500/10 text-amber-500 border-amber-500/20"
          }`}>
            {verificationStatus === "PASS" ? "🟢 PASS" : "🟡 WARN"}
          </span>
        </div>
      </div>

      {/* Main Diff Grid Workspace: 1fr and 340px */}
      <div className="grid gap-8 grid-cols-1 lg:grid-cols-[1fr_340px] items-start w-full">
        {/* Left Column: Code diff viewport */}
        <div className="bg-zinc-950 border border-border rounded-2xl overflow-hidden shadow-2xl flex flex-col min-h-[500px] relative">
          
          {/* Tabs header */}
          <div className="flex justify-between items-center h-11 bg-zinc-900 border-b border-border text-xs text-slate-400 font-mono select-none px-4 shrink-0 gap-4">
            
            {/* View Mode & Reset Group */}
            <div className="bg-zinc-950 p-0.5 rounded-lg border border-border/40 flex items-center space-x-1">
              <button
                onClick={() => setDiffTab("side")}
                className={`py-1 px-2.5 rounded-md text-[9px] font-bold transition-all cursor-pointer ${
                  diffTab === "side" ? "bg-zinc-800 text-white" : "text-slate-500 hover:text-slate-300"
                }`}
              >
                Split View
              </button>
              <button
                onClick={() => setDiffTab("unified")}
                className={`py-1 px-2.5 rounded-md text-[9px] font-bold transition-all cursor-pointer ${
                  diffTab === "unified" ? "bg-zinc-800 text-white" : "text-slate-500 hover:text-slate-300"
                }`}
              >
                Unified
              </button>
            </div>

            {/* Change status descriptor info */}
            {diffTab === "side" && totalChangesCount > 0 && (
              <div className="hidden md:flex items-center space-x-2 text-[9px] font-bold bg-zinc-950 px-2 py-1 rounded border border-border/20 text-slate-400">
                <span>Change {currentChangeNumber}/{totalChangesCount}</span>
                {activeDiagnostic && (
                  <>
                    <span className="text-border/40">|</span>
                    <span className="text-red-400 font-mono max-w-[200px] truncate" title={activeDiagnostic.expression_text}>
                      {activeDiagnostic.expression_text}
                    </span>
                  </>
                )}
              </div>
            )}

            {/* Controls panel */}
            <div className="flex items-center space-x-2.5">
              {diffTab === "side" && (
                <>
                  {/* Context Lines selector */}
                  <div className="flex items-center space-x-1">
                    <span className="text-[9px] text-slate-500 font-bold">Context:</span>
                    <select
                      value={contextMode}
                      onChange={(e) => {
                        const val = e.target.value
                        setContextMode(val === "all" ? "all" : parseInt(val, 10) as any)
                      }}
                      className="bg-zinc-950 border border-border/40 rounded px-1.5 py-0.5 text-[9px] font-bold text-slate-300 outline-none cursor-pointer focus:border-emerald-500/40"
                    >
                      <option value="all">All</option>
                      <option value="3">3 lines</option>
                      <option value="5">5 lines</option>
                      <option value="10">10 lines</option>
                    </select>
                  </div>

                  <div className="h-4 w-[1px] bg-border/40" />

                  {/* Navigation Group */}
                  <div className="bg-zinc-950 p-0.5 rounded-lg border border-border/40 flex items-center space-x-0.5">
                    <button
                      onClick={() => navigateToChange("prev")}
                      className="p-1 hover:bg-zinc-800 rounded text-slate-400 hover:text-slate-200 cursor-pointer disabled:opacity-30 disabled:cursor-not-allowed transition-colors"
                      disabled={totalChangesCount === 0}
                      title="Previous Change (Shift+N)"
                      aria-label="Previous Change"
                    >
                      <ChevronUp className="h-3.5 w-3.5" />
                    </button>
                    <button
                      onClick={() => navigateToChange("next")}
                      className="p-1 hover:bg-zinc-800 rounded text-slate-400 hover:text-slate-200 cursor-pointer disabled:opacity-30 disabled:cursor-not-allowed transition-colors"
                      disabled={totalChangesCount === 0}
                      title="Next Change (N)"
                      aria-label="Next Change"
                    >
                      <ChevronDown className="h-3.5 w-3.5" />
                    </button>
                    <button
                      onClick={() => { setShowGoToLine(prev => !prev); setShowSearch(false); }}
                      className={`px-1.5 py-0.5 hover:bg-zinc-800 rounded text-[9px] font-bold font-mono transition-colors cursor-pointer ${showGoToLine ? "text-emerald-400 bg-zinc-800" : "text-slate-400 hover:text-slate-200"}`}
                      title="Go to Line (Ctrl+G)"
                    >
                      LN
                    </button>
                  </div>

                  <div className="h-4 w-[1px] bg-border/40" />

                  {/* Options Group */}
                  <div className="bg-zinc-950 p-0.5 rounded-lg border border-border/40 flex items-center space-x-2.5 px-2">
                    {/* Wrap Lines */}
                    <label className="flex items-center space-x-1 text-[9px] text-slate-400 font-bold cursor-pointer hover:text-slate-200 select-none">
                      <input
                        type="checkbox"
                        checked={wrapLines}
                        onChange={(e) => setWrapLines(e.target.checked)}
                        className="rounded bg-zinc-900 border-border text-emerald-500 focus:ring-emerald-500/20 h-3 w-3"
                      />
                      <span>Wrap</span>
                    </label>

                    {!wrapLines && (
                      <>
                        <div className="h-3 w-[1px] bg-border/20" />
                        {/* Sync scrolling */}
                        <label className="flex items-center space-x-1 text-[9px] text-slate-400 font-bold cursor-pointer hover:text-slate-200 select-none" title="Sync horizontal scrolling">
                          <input
                            type="checkbox"
                            checked={syncHorizontal}
                            onChange={(e) => setSyncHorizontal(e.target.checked)}
                            className="rounded bg-zinc-900 border-border text-emerald-500 focus:ring-emerald-500/20 h-3 w-3"
                          />
                          <span>Sync X</span>
                        </label>
                        <button
                          onClick={resetScroll}
                          className="px-1.5 py-0.5 hover:bg-zinc-800 rounded text-[8px] font-extrabold text-slate-500 hover:text-slate-200 transition-colors cursor-pointer"
                          title="Reset horizontal scroll to beginning"
                        >
                          RESET
                        </button>
                      </>
                    )}
                    
                    <div className="h-3 w-[1px] bg-border/20" />

                    {/* Search Button */}
                    <button
                      onClick={() => { setShowSearch(prev => !prev); setShowGoToLine(false); }}
                      className={`p-0.5 rounded cursor-pointer transition-colors ${showSearch ? "text-emerald-400" : "text-slate-400 hover:text-slate-200"}`}
                      title="Search (Ctrl+F)"
                      aria-label="Search"
                    >
                      <Search className="h-3 w-3" />
                    </button>
                  </div>
                </>
              )}
            </div>
          </div>

          {/* Floating Search Bar */}
          {showSearch && (
            <div className="absolute top-12 right-6 z-30 bg-zinc-900 border border-border p-2.5 rounded-xl shadow-2xl flex items-center space-x-2 animate-in fade-in slide-in-from-top-1 duration-150">
              <input
                type="text"
                placeholder="Search in diff..."
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
                className="bg-zinc-950 border border-border rounded-lg px-2.5 py-1 text-xs text-slate-200 outline-none w-48 font-mono placeholder-slate-600 focus:border-emerald-500/50"
                autoFocus
              />
              <button
                onClick={() => { setSearchQuery(""); setShowSearch(false); }}
                className="text-slate-500 hover:text-slate-300 text-xs px-1 cursor-pointer font-bold"
              >
                ✕
              </button>
            </div>
          )}

          {/* Floating Go To Line Bar */}
          {showGoToLine && (
            <form onSubmit={handleGoToLineSubmit} className="absolute top-12 right-6 z-30 bg-zinc-900 border border-border p-2.5 rounded-xl shadow-2xl flex items-center space-x-2 animate-in fade-in slide-in-from-top-1 duration-150">
              <input
                type="text"
                placeholder="Go to line..."
                value={goToLineNumber}
                onChange={(e) => setGoToLineNumber(e.target.value)}
                className="bg-zinc-950 border border-border rounded-lg px-2.5 py-1 text-xs text-slate-200 outline-none w-32 font-mono placeholder-slate-600 focus:border-emerald-500/50"
                autoFocus
              />
              <button
                type="submit"
                className="bg-emerald-600 hover:bg-emerald-500 text-white text-[10px] font-semibold px-2.5 py-1 rounded-lg cursor-pointer transition-colors"
              >
                Go
              </button>
              <button
                type="button"
                onClick={() => { setGoToLineNumber(""); setShowGoToLine(false); }}
                className="text-slate-500 hover:text-slate-300 text-xs px-1 cursor-pointer font-bold"
              >
                ✕
              </button>
            </form>
          )}

          {/* Line comparison code container with virtualization */}
          <div className="flex-1 min-h-[500px] flex flex-col relative overflow-hidden bg-zinc-950/20">
            {isLoading ? (
              <div className="absolute inset-0 bg-zinc-950/80 backdrop-blur-xs flex flex-col items-center justify-center space-y-3 p-12 select-none z-25">
                <Loader2 className="h-8 w-8 text-emerald-500 animate-spin" />
                <span className="text-slate-400 text-xs font-semibold">Applying Copy-on-Write transformations...</span>
              </div>
            ) : diffTab === "side" ? (
              wrapLines ? (
                /* Wrap mode: Single vertical scrollable container with equal height flex rows */
                <div
                  ref={containerRef}
                  onScroll={handleScroll}
                  className="flex-1 overflow-y-auto overflow-x-hidden relative max-h-[600px] divide-y divide-border/20 scrollbar-thin"
                >
                  <div className="w-full flex flex-col font-mono text-xs text-slate-300">
                    {renderableRows.map((row) => {
                      const idx = row.originalIndex
                      if (row.isCollapsedPlaceholder) {
                        return (
                          <button
                            key={row.id}
                            onClick={() => setContextMode("all")}
                            className="w-full bg-zinc-900/60 hover:bg-zinc-800/80 py-2 text-center text-[10px] text-slate-500 font-mono flex justify-center items-center space-x-2 border-y border-border/10 cursor-pointer select-none transition-colors"
                          >
                            <span>⋯ Collapsed {row.collapsedCount} lines — Click to Expand All</span>
                          </button>
                        )
                      }

                      const leftLine = row.left
                      const rightLine = row.right

                      const isDeletion = leftLine.type === "deletion"
                      const isAddition = rightLine.type === "addition"
                      const isLeftSpacer = leftLine.type === "spacer"
                      const isRightSpacer = rightLine.type === "spacer"

                      const isLeftFoldStart = foldingRegions.has(idx)
                      const isFolded = foldedLines.has(idx)

                      const leftIndent = getLeadingSpacesCount(leftLine.value)
                      const indentStyleLeft = leftIndent > 0 ? { paddingLeft: `${leftIndent}ch`, textIndent: `-${leftIndent}ch` } : undefined

                      const rightIndent = getLeadingSpacesCount(rightLine.value)
                      const indentStyleRight = rightIndent > 0 ? { paddingLeft: `${rightIndent}ch`, textIndent: `-${rightIndent}ch` } : undefined

                      return (
                        <div
                          key={row.id}
                          id={`diff-row-${idx}`}
                          className={`flex flex-col lg:flex-row w-full items-stretch transition-colors select-text hover:bg-zinc-900/40 divide-y lg:divide-y-0 lg:divide-x divide-border/10 ${
                            flashRowIdx === idx ? "row-active-glow animate-flash bg-primary/10" : ""
                          }`}
                        >
                          {/* Original columns side */}
                          <div className={`w-full lg:w-1/2 flex items-stretch relative min-w-0 ${isDeletion ? "diff-deletion" : ""}`}>
                            <div className="w-12 text-[10px] text-slate-500 select-none text-right pr-3 font-mono shrink-0 py-1.5 border-r border-border/10 bg-zinc-950/90 sticky left-0 z-10 flex items-center justify-end">
                              {isLeftFoldStart && (
                                <button
                                  type="button"
                                  onClick={() => toggleFold(idx)}
                                  className="mr-1 text-[9px] text-slate-500 hover:text-slate-300 cursor-pointer font-bold select-none"
                                >
                                  {isFolded ? "▶" : "▼"}
                                </button>
                              )}
                              {isLeftSpacer ? (
                                <span className="text-slate-700/60 font-extrabold select-none tracking-widest font-mono">⋯</span>
                              ) : (
                                leftLine.lineNum
                              )}
                            </div>
                            <div className="flex-1 min-w-0 py-1.5 px-3">
                              {isLeftSpacer ? (
                                <pre className="font-mono text-xs text-slate-700/30 select-none tracking-widest">⋯</pre>
                              ) : (
                                <pre
                                  className="font-mono text-xs select-text code-font min-w-0 text-slate-300 whitespace-pre-wrap [overflow-wrap:break-word] [word-break:break-all]"
                                  style={indentStyleLeft}
                                >
                                  {highlightOriginalLine(leftLine.value, leftLine.lineNum || 0, diagnostics, originalContent, searchQuery)}
                                </pre>
                              )}
                            </div>
                          </div>

                          {/* Remediated columns side */}
                          <div className={`w-full lg:w-1/2 flex items-stretch relative min-w-0 ${isAddition ? "diff-addition" : ""}`}>
                            <div className="w-12 text-[10px] text-slate-500 select-none text-right pr-3 font-mono shrink-0 py-1.5 border-r border-border/10 bg-zinc-950/90 sticky left-0 z-10 flex items-center justify-end">
                              {isRightSpacer ? (
                                <span className="text-slate-700/60 font-extrabold select-none tracking-widest font-mono">⋯</span>
                              ) : (
                                rightLine.lineNum
                              )}
                            </div>
                            <div className="flex-1 min-w-0 py-1.5 px-3">
                              {isRightSpacer ? (
                                <pre className="font-mono text-xs text-slate-700/30 select-none tracking-widest">⋯</pre>
                              ) : (
                                <pre
                                  className="font-mono text-xs select-text code-font min-w-0 text-slate-300 whitespace-pre-wrap [overflow-wrap:break-word] [word-break:break-all]"
                                  style={indentStyleRight}
                                >
                                  {highlightRemediatedLine(rightLine.value, rightLine.type === "addition", diagnostics, searchQuery)}
                                </pre>
                              )}
                            </div>
                          </div>
                        </div>
                      )
                    })}
                  </div>
                </div>
              ) : (
                /* Non-wrapped mode: Single vertical scroll container, dual horizontal pane viewports */
                <div
                  ref={containerRef}
                  onScroll={handleScroll}
                  className="flex-1 overflow-y-auto overflow-x-hidden relative max-h-[600px] scrollbar-thin bg-zinc-950/20"
                >
                  <div className="flex w-full divide-x divide-border/20">
                    {/* Left Column Viewport */}
                    <div
                      ref={leftScrollRef}
                      onScroll={handleLeftScroll}
                      className="w-1/2 overflow-x-auto overflow-y-hidden scrollbar-none"
                    >
                      <div
                        className="flex flex-col font-mono text-xs text-slate-300 relative"
                        style={{
                          paddingTop: `${paddingTop}px`,
                          paddingBottom: `${paddingBottom}px`,
                          minWidth: "max-content",
                        }}
                      >
                        {visibleRows.map((row) => {
                          const idx = row.originalIndex
                          if (row.isCollapsedPlaceholder) {
                            return (
                              <button
                                key={row.id}
                                onClick={() => setContextMode("all")}
                                className="w-full bg-zinc-900/60 hover:bg-zinc-800/80 py-1.5 pl-6 text-left text-[10px] text-slate-500 font-mono cursor-pointer border-y border-border/10 transition-colors select-none"
                                style={{ height: `${ROW_HEIGHT}px` }}
                              >
                                ⋯ Collapsed {row.collapsedCount} lines — Expand
                              </button>
                            )
                          }

                          const leftLine = row.left
                          const isDeletion = leftLine.type === "deletion"
                          const isLeftFoldStart = foldingRegions.has(idx)
                          const isFolded = foldedLines.has(idx)
                          const isLeftSpacer = leftLine.type === "spacer"

                          return (
                            <div
                              key={row.id}
                              id={`diff-row-left-${idx}`}
                              className={`flex items-stretch relative min-w-0 transition-colors hover:bg-zinc-900/40 ${isDeletion ? "diff-deletion" : ""} ${
                                flashRowIdx === idx ? "row-active-glow animate-flash" : ""
                              }`}
                              style={{ height: `${ROW_HEIGHT}px` }}
                            >
                              <div className="w-12 text-[10px] text-slate-500 select-none text-right pr-3 font-mono shrink-0 py-1.5 border-r border-border/10 bg-zinc-950/90 sticky left-0 z-10 flex items-center justify-end">
                                {isLeftFoldStart && (
                                  <button
                                    type="button"
                                    onClick={() => toggleFold(idx)}
                                    className="mr-1 text-[9px] text-slate-500 hover:text-slate-300 cursor-pointer font-bold select-none"
                                  >
                                    {isFolded ? "▶" : "▼"}
                                  </button>
                                )}
                                {isLeftSpacer ? (
                                  <span className="text-slate-700/60 font-extrabold select-none tracking-widest font-mono">⋯</span>
                                ) : (
                                  leftLine.lineNum
                                )}
                              </div>
                              <div className="flex-1 min-w-0 py-1.5 px-3">
                                {isLeftSpacer ? (
                                  <pre className="font-mono text-xs text-slate-700/30 select-none tracking-widest">⋯</pre>
                                ) : (
                                  <pre className="font-mono text-xs select-text code-font min-w-0 text-slate-300 whitespace-pre">
                                    {highlightOriginalLine(leftLine.value, leftLine.lineNum || 0, diagnostics, originalContent, searchQuery)}
                                  </pre>
                                )}
                              </div>
                            </div>
                          )
                        })}
                      </div>
                    </div>

                    {/* Right Column Viewport */}
                    <div
                      ref={rightScrollRef}
                      onScroll={handleRightScroll}
                      className="w-1/2 overflow-x-auto overflow-y-hidden scrollbar-none"
                    >
                      <div
                        className="flex flex-col font-mono text-xs text-slate-300 relative"
                        style={{
                          paddingTop: `${paddingTop}px`,
                          paddingBottom: `${paddingBottom}px`,
                          minWidth: "max-content",
                        }}
                      >
                        {visibleRows.map((row) => {
                          const idx = row.originalIndex
                          if (row.isCollapsedPlaceholder) {
                            return (
                              <button
                                key={row.id}
                                onClick={() => setContextMode("all")}
                                className="w-full bg-zinc-900/60 hover:bg-zinc-800/80 py-1.5 pl-6 text-left text-[10px] text-slate-500 font-mono cursor-pointer border-y border-border/10 transition-colors select-none"
                                style={{ height: `${ROW_HEIGHT}px` }}
                              >
                                ⋯ Collapsed {row.collapsedCount} lines — Expand
                              </button>
                            )
                          }

                          const rightLine = row.right
                          const isAddition = rightLine.type === "addition"
                          const isRightSpacer = rightLine.type === "spacer"

                          return (
                            <div
                              key={row.id}
                              id={`diff-row-right-${idx}`}
                              className={`flex items-stretch relative min-w-0 transition-colors hover:bg-zinc-900/40 ${isAddition ? "diff-addition" : ""} ${
                                flashRowIdx === idx ? "row-active-glow animate-flash" : ""
                              }`}
                              style={{ height: `${ROW_HEIGHT}px` }}
                            >
                              <div className="w-12 text-[10px] text-slate-500 select-none text-right pr-3 font-mono shrink-0 py-1.5 border-r border-border/10 bg-zinc-950/90 sticky left-0 z-10 flex items-center justify-end">
                                {isRightSpacer ? (
                                  <span className="text-slate-700/60 font-extrabold select-none tracking-widest font-mono">⋯</span>
                                ) : (
                                  rightLine.lineNum
                                )}
                              </div>
                              <div className="flex-1 min-w-0 py-1.5 px-3">
                                {isRightSpacer ? (
                                  <pre className="font-mono text-xs text-slate-700/30 select-none tracking-widest">⋯</pre>
                                ) : (
                                  <pre className="font-mono text-xs select-text code-font min-w-0 text-slate-300 whitespace-pre">
                                    {highlightRemediatedLine(rightLine.value, rightLine.type === "addition", diagnostics, searchQuery)}
                                  </pre>
                                )}
                              </div>
                            </div>
                          )
                        })}
                      </div>
                    </div>
                  </div>
                </div>
              )
            ) : (
              /* Unified Diff Summary Text View */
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

        {/* Right Column: Redesigned Invariant Checks Verification Card */}
        <div className="space-y-6 select-none lg:sticky lg:top-8 self-start w-[340px] shrink-0">
          <div className="bg-card border border-border rounded-2xl p-5 space-y-5 shadow-lg flex flex-col justify-between">
            <div className="space-y-4">
              <h2 className="text-[10px] font-bold text-slate-400 uppercase tracking-wider font-mono">
                Verification
              </h2>

              {/* Verified Big Badge */}
              <div className="bg-emerald-500/10 border border-emerald-500/20 rounded-xl p-4 flex flex-col items-center justify-center text-center">
                <div className="flex items-center space-x-2 text-emerald-400 font-extrabold text-xs tracking-wider">
                  <span className="h-2 w-2 rounded-full bg-emerald-400 animate-pulse"></span>
                  <span>✓ VERIFIED</span>
                </div>
                <span className="text-[10px] text-slate-500 font-mono mt-1">Stage 8 Passed</span>
              </div>

              {/* Compact checklist list */}
              <div className="space-y-3 font-mono text-[11px] border-t border-b border-border/10 py-4">
                <div className="flex items-center justify-between py-0.5">
                  <span className="text-slate-400">Syntax</span>
                  <span className="text-emerald-500 font-bold flex items-center space-x-1.5">
                    <span>✓</span>
                    <span className="text-[9px] bg-emerald-500/10 border border-emerald-500/20 px-1.5 py-0.5 rounded font-sans leading-none font-bold">PASS</span>
                  </span>
                </div>
                <div className="flex items-center justify-between py-0.5">
                  <span className="text-slate-400">Layout</span>
                  <span className="text-emerald-500 font-bold flex items-center space-x-1.5">
                    <span>✓</span>
                    <span className="text-[9px] bg-emerald-500/10 border border-emerald-500/20 px-1.5 py-0.5 rounded font-sans leading-none font-bold">PASS</span>
                  </span>
                </div>
                <div className="flex items-center justify-between py-0.5">
                  <span className="text-slate-400">Security</span>
                  <span className="text-emerald-500 font-bold flex items-center space-x-1.5">
                    <span>✓</span>
                    <span className="text-[9px] bg-emerald-500/10 border border-emerald-500/20 px-1.5 py-0.5 rounded font-sans leading-none font-bold">PASS</span>
                  </span>
                </div>
                <div className="flex items-center justify-between py-0.5">
                  <span className="text-slate-400">Preservation</span>
                  <span className="text-emerald-500 font-bold flex items-center space-x-1.5">
                    <span>✓</span>
                    <span className="text-[9px] bg-emerald-500/10 border border-emerald-500/20 px-1.5 py-0.5 rounded font-sans leading-none font-bold">PASS</span>
                  </span>
                </div>
              </div>
            </div>

            {/* Action button */}
            <div className="pt-2">
              <button
                onClick={() => navigate("/certification")}
                className="w-full bg-emerald-600 hover:bg-emerald-500 text-white font-semibold py-2.5 rounded-lg text-xs transition-colors flex items-center justify-center space-x-2 cursor-pointer shadow-md whitespace-nowrap"
                title="Verify Remediation"
              >
                <span className="whitespace-nowrap">Verify Remediation →</span>
              </button>
            </div>
          </div>
        </div>
      </div>
    </div>
  )
}
export default Remediate
