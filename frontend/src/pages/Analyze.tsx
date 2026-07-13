import React, { useState, useRef, useMemo } from "react"
import { useNavigate } from "react-router-dom"
import {
  UploadCloud,
  FileCode2,
  Terminal,
  AlertTriangle,
  Play,
  RotateCcw,
  Search,
  Filter,
  Loader2,
} from "lucide-react"
import { useScanStore } from "../store/scan"
import { usePipelineStore } from "../store/pipeline"
import { getCompilerService } from "../services/compiler/adapter"

export const Analyze: React.FC = () => {
  const navigate = useNavigate()
  const [isDragging, setIsDragging] = useState(false)
  const [rawText, setRawText] = useState("")
  const [fileError, setFileError] = useState<string | null>(null)
  const [fileName, setFileName] = useState("workflow.yml")

  // Search, filter, and sorting states
  const [searchQuery, setSearchQuery] = useState("")
  const [filterClass, setFilterClass] = useState("ALL")
  const [filterAction, setFilterAction] = useState("ALL")
  const [sortField, setSortField] = useState<"job_id" | "step">("job_id")
  const [sortOrder, setSortOrder] = useState<"asc" | "desc">("asc")

  const fileInputRef = useRef<HTMLInputElement>(null)
  const activeControllerRef = useRef<AbortController | null>(null)

  const {
    originalContent,
    analysisResults,
    selectedDiagnostic,
    setOriginalContent,
    setAnalysisResults,
    setSelectedDiagnostic,
    resetScan,
    jobQueueState,
    setJobQueueState,
    progressState,
    setProgressState,
    addFileHistory,
  } = useScanStore()

  const { startSimulation, resetPipeline } = usePipelineStore()

  const processFileContent = async (name: string, content: string) => {
    if (!content.trim()) {
      setFileError("File content appears to be empty.")
      return
    }

    const ext = name.split(".").pop()?.toLowerCase()
    if (ext !== "yml" && ext !== "yaml") {
      setFileError("Only .yml and .yaml files are accepted.")
      return
    }

    if (content.length > 2097152) {
      setFileError("File exceeds the maximum limit of 2 MB.")
      return
    }

    // Cancel active request if any
    if (activeControllerRef.current) {
      activeControllerRef.current.abort()
    }

    const controller = new AbortController()
    activeControllerRef.current = controller

    resetScan()
    resetPipeline()
    setFileError(null)
    setFileName(name)
    setSearchQuery("")
    setFilterClass("ALL")
    setFilterAction("ALL")

    setOriginalContent(content)
    addFileHistory(name, content)

    setJobQueueState("queued")
    setProgressState("uploading")

    await new Promise((r) => setTimeout(r, 350))

    setJobQueueState("running")
    setProgressState("analyzing")

    try {
      const compiler = getCompilerService()
      const results = await compiler.analyze(content, name, controller.signal)

      setAnalysisResults(results)
      setJobQueueState("finished")
      setProgressState("done")

      // Selection is synchronized automatically via useEffect
      setSelectedDiagnostic(null)
    } catch (err: any) {
      if (controller.signal.aborted) {
        return
      }
      setFileError(err.message || "Unable to analyze workflow. Please try again.")
      setJobQueueState("failed")
      setProgressState("idle")
      resetScan()
    } finally {
      if (activeControllerRef.current === controller) {
        activeControllerRef.current = null
      }
    }
  }

  const handleFileChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0]
    if (!file) return

    const reader = new FileReader()
    reader.onload = (event) => {
      const text = event.target?.result as string
      processFileContent(file.name, text)
    }
    reader.readAsText(file)
  }

  const handleDragOver = (e: React.DragEvent<HTMLDivElement>) => {
    e.preventDefault()
    setIsDragging(true)
  }

  const handleDragLeave = () => {
    setIsDragging(false)
  }

  const handleDrop = (e: React.DragEvent<HTMLDivElement>) => {
    e.preventDefault()
    setIsDragging(false)

    const file = e.dataTransfer.files?.[0]
    if (!file) return

    const reader = new FileReader()
    reader.onload = (event) => {
      const text = event.target?.result as string
      processFileContent(file.name, text)
    }
    reader.readAsText(file)
  }

  const handlePasteSubmit = () => {
    processFileContent("workflow_paste.yml", rawText)
  }

  const handleRunAnalysis = async () => {
    if (!originalContent) return
    const diagnostics = analysisResults?.diagnostics || []
    
    // We run the pipeline (which triggers real API calls under the hood)
    navigate("/pipeline")
    await startSimulation(fileName, originalContent, diagnostics)
  }

  const handleReset = () => {
    if (activeControllerRef.current) {
      activeControllerRef.current.abort()
    }
    resetScan()
    resetPipeline()
    setRawText("")
    setFileError(null)
    setSearchQuery("")
    setFilterClass("ALL")
    setFilterAction("ALL")
  }

  // Memoize filtered and sorted diagnostics to prevent unnecessary re-renders
  const filteredDiagnostics = useMemo(() => {
    const diagnosticsList = analysisResults?.diagnostics || []
    return diagnosticsList
      .filter((entry) => {
        const matchesSearch =
          entry.job_id.toLowerCase().includes(searchQuery.toLowerCase()) ||
          entry.expression_text.toLowerCase().includes(searchQuery.toLowerCase())

        const matchesClass =
          filterClass === "ALL" ? true : entry.classification === filterClass

        const matchesAction =
          filterAction === "ALL" ? true : entry.action === filterAction

        return matchesSearch && matchesClass && matchesAction
      })
      .sort((a, b) => {
        let comparison = 0
        if (sortField === "job_id") {
          comparison = a.job_id.localeCompare(b.job_id)
        } else {
          comparison = a.step - b.step
        }
        return sortOrder === "asc" ? comparison : -comparison
      })
  }, [analysisResults, searchQuery, filterClass, filterAction, sortField, sortOrder])

  // Synchronize selection with sorted/filtered list
  React.useEffect(() => {
    if (filteredDiagnostics.length > 0) {
      const stillExists = filteredDiagnostics.some(
        (d) =>
          d.job_id === selectedDiagnostic?.job_id &&
          d.step === selectedDiagnostic?.step &&
          d.startOffset === selectedDiagnostic?.startOffset &&
          d.expression_text === selectedDiagnostic?.expression_text
      )
      if (!selectedDiagnostic || !stillExists) {
        setSelectedDiagnostic(filteredDiagnostics[0])
      }
    } else {
      setSelectedDiagnostic(null)
    }
  }, [filteredDiagnostics, selectedDiagnostic, setSelectedDiagnostic])

  const toggleSort = (field: "job_id" | "step") => {
    if (sortField === field) {
      setSortOrder(sortOrder === "asc" ? "desc" : "asc")
    } else {
      setSortField(field)
      setSortOrder("asc")
    }
  }

  // Progress Bar Helper
  const getProgressPercentage = () => {
    switch (progressState) {
      case "uploading":
        return 25
      case "analyzing":
        return 60
      case "transforming":
        return 80
      case "done":
        return 100
      default:
        return 0
    }
  }

  const getProgressLabel = () => {
    switch (progressState) {
      case "uploading":
        return "Reading workflow..."
      case "analyzing":
        return "Performing security analysis..."
      case "transforming":
        return "Building CST nodes..."
      case "done":
        return "Analysis complete"
      default:
        return "Idle"
    }
  }

  // Count Jobs/Steps/Expressions
  const uniqueJobsCount = useMemo(() => {
    const diagnosticsList = analysisResults?.diagnostics || []
    return new Set(diagnosticsList.map((d) => d.job_id)).size
  }, [analysisResults])

  const uniqueStepsCount = useMemo(() => {
    const diagnosticsList = analysisResults?.diagnostics || []
    return new Set(diagnosticsList.map((d) => `${d.job_id}-${d.step}`)).size
  }, [analysisResults])

  const expressionsCount = analysisResults?.diagnostics?.length || 0
  const untrustedCount = useMemo(() => {
    const diagnosticsList = analysisResults?.diagnostics || []
    return diagnosticsList.filter((d) => d.classification === "UNTRUSTED").length
  }, [analysisResults])

  return (
    <div className="space-y-6">
      {/* Page Title */}
      <div className="flex justify-between items-start shrink-0 select-none">
        <div>
          <h1 className="text-3xl font-bold tracking-tight text-white flex items-center space-x-3">
            <Terminal className="h-8 w-8 text-emerald-500" />
            <span>Workflow Analysis</span>
          </h1>
          <p className="text-slate-400 mt-2">
            Ingest a GHA YAML script to extract context variables and evaluate shell command injection sinks.
          </p>
        </div>

        {originalContent && jobQueueState !== "running" && (
          <div className="flex space-x-3">
            <button
              onClick={handleReset}
              className="bg-zinc-800 hover:bg-zinc-700 border border-zinc-700 text-slate-200 px-4 py-2.5 rounded-lg text-sm font-semibold flex items-center space-x-2 transition-colors cursor-pointer"
            >
              <RotateCcw className="h-4 w-4 text-slate-400" />
              <span>Reset</span>
            </button>
            <button
              onClick={handleRunAnalysis}
              className="bg-emerald-600 hover:bg-emerald-500 text-white px-5 py-2.5 rounded-lg text-sm font-semibold flex items-center space-x-2 transition-all cursor-pointer shadow-[0_0_15px_rgba(16,185,129,0.15)]"
            >
              <Play className="h-4 w-4 fill-white" />
              <span>Execute Pipeline</span>
            </button>
          </div>
        )}
      </div>

      {/* Progress Bar / Queue banner */}
      {jobQueueState !== "idle" && jobQueueState !== "finished" && (
        <div className="bg-zinc-950 border border-border p-4 rounded-xl space-y-2 shrink-0 select-none">
          <div className="flex justify-between text-xs font-semibold text-slate-300">
            <span className="font-mono flex items-center space-x-1.5">
              <Loader2 className="h-3.5 w-3.5 text-emerald-500 animate-spin" />
              <span>{getProgressLabel()}</span>
            </span>
            <span className="font-mono text-emerald-500">{getProgressPercentage()}%</span>
          </div>
          <div className="h-1.5 w-full bg-zinc-800 rounded-full overflow-hidden">
            <div
              className="h-full bg-emerald-500 transition-all duration-300 rounded-full"
              style={{ width: `${getProgressPercentage()}%` }}
            ></div>
          </div>
        </div>
      )}

      {fileError && (
        <div className="bg-red-500/10 border border-red-500/20 text-red-500 p-4 rounded-xl flex items-start space-x-3 text-sm shrink-0">
          <AlertTriangle className="h-5 w-5 shrink-0 mt-0.5" />
          <div>
            <span className="font-semibold">Error:</span> {fileError}
          </div>
        </div>
      )}

      {/* Main Content Area */}
      <div className="flex-1 min-h-0 relative">
        {jobQueueState === "running" ? (
          /* Analyzing loader state */
          <div className="absolute inset-0 bg-background/50 backdrop-blur-xs flex flex-col items-center justify-center space-y-4 select-none">
            <Loader2 className="h-10 w-10 text-emerald-500 animate-spin" />
            <p className="text-sm text-slate-300 font-medium">Analyzing workflow structure...</p>
            <p className="text-[10px] text-slate-500 font-mono">Parsing YAML and building CST...</p>
          </div>
        ) : !originalContent ? (
          /* Upload / Ingest view */
          <div className="space-y-8 max-w-4xl mx-auto py-8">
            <div
              onDragOver={handleDragOver}
              onDragLeave={handleDragLeave}
              onDrop={handleDrop}
              onClick={() => fileInputRef.current?.click()}
              className={`border-2 border-dashed rounded-2xl p-12 text-center cursor-pointer transition-all flex flex-col items-center justify-center space-y-4 select-none ${
                isDragging
                  ? "border-emerald-500 bg-emerald-500/5 shadow-[0_0_15px_rgba(16,185,129,0.1)]"
                  : "border-border bg-card hover:border-zinc-700"
              }`}
            >
              <input
                type="file"
                ref={fileInputRef}
                onChange={handleFileChange}
                accept=".yml,.yaml"
                className="hidden"
              />
              <div
                className={`p-4 rounded-full border transition-colors ${
                  isDragging
                    ? "bg-emerald-500/20 border-emerald-500/30 text-emerald-400"
                    : "bg-zinc-900 border-border text-slate-400"
                }`}
              >
                <UploadCloud className="h-10 w-10" />
              </div>
              <div className="space-y-1">
                <p className="text-sm font-semibold text-slate-200">
                  Drag and drop your workflow file here
                </p>
                <p className="text-xs text-slate-500">
                  Supports .yml or .yaml (max size 2MB)
                </p>
              </div>
              <button
                type="button"
                className="bg-zinc-800 hover:bg-zinc-700 border border-zinc-700 px-4 py-2 rounded-lg text-xs font-semibold text-slate-300 transition-colors"
              >
                Select File
              </button>
            </div>

            <div className="relative flex py-2 items-center">
              <div className="flex-grow border-t border-border"></div>
              <span className="flex-shrink mx-4 text-slate-500 font-mono text-[10px]">
                OR PASTE CODE
              </span>
              <div className="flex-grow border-t border-border"></div>
            </div>

            <div className="bg-card border border-border rounded-2xl p-6 space-y-4">
              <div className="flex items-center space-x-2 text-xs font-mono text-slate-400">
                <FileCode2 className="h-4 w-4" />
                <span>workflow.yml</span>
              </div>
              <textarea
                value={rawText}
                onChange={(e) => setRawText(e.target.value)}
                className="w-full h-64 p-4 bg-zinc-950 border border-border rounded-xl text-mono text-xs focus:outline-none focus:ring-1 focus:ring-emerald-500 text-slate-300 font-mono leading-relaxed"
                placeholder={"# Paste your raw GitHub Actions workflow YAML script here...\nname: Insecure CI\non: [issues]\njobs:..."}
              />
              <div className="flex justify-end">
                <button
                  onClick={handlePasteSubmit}
                  disabled={!rawText.trim()}
                  className="bg-emerald-600 disabled:opacity-50 disabled:cursor-not-allowed hover:bg-emerald-500 text-white px-6 py-2.5 rounded-lg text-sm font-semibold transition-colors cursor-pointer"
                >
                  Load Workflow
                </button>
              </div>
            </div>
          </div>
        ) : (
          /* Split screen analysis workspace */
          <div className="space-y-6">
            {/* Top Summary Stats */}
            <div className="bg-card border border-border p-4 rounded-xl grid grid-cols-2 md:grid-cols-5 gap-4 text-xs font-mono select-none shrink-0">
              <div>
                <span className="text-[9px] text-slate-500 block">FILE NAME</span>
                <span className="font-bold text-slate-200 block truncate">{fileName}</span>
              </div>
              <div>
                <span className="text-[9px] text-slate-500 block">JOBS COUNT</span>
                <span className="font-bold text-slate-200 block">{uniqueJobsCount}</span>
              </div>
              <div>
                <span className="text-[9px] text-slate-500 block">STEPS COUNT</span>
                <span className="font-bold text-slate-200 block">{uniqueStepsCount}</span>
              </div>
              <div>
                <span className="text-[9px] text-slate-500 block">TOTAL EXPRESSIONS</span>
                <span className="font-bold text-slate-200 block">{expressionsCount}</span>
              </div>
              <div>
                <span className="text-[9px] text-slate-500 block">UNTRUSTED SINKS</span>
                <span className={`font-bold block ${untrustedCount > 0 ? "text-red-500 animate-pulse font-bold" : "text-emerald-500"}`}>
                  {untrustedCount}
                </span>
              </div>
            </div>

            <div className="flex gap-6 w-full h-[520px] min-h-0 shrink-0">
              {/* Left Column: YAML Code Highlight Viewer */}
              <div className="w-[58%] bg-zinc-950 border border-border rounded-2xl flex flex-col min-h-0 h-full shadow-2xl">
                <div className="h-11 bg-zinc-900 border-b border-border flex items-center px-6 select-none shrink-0">
                  <span className="text-xs font-mono text-slate-400 uppercase">
                    YAML Source View
                  </span>
                </div>
                <div className="flex-1 overflow-auto py-4 select-text">
                  {(() => {
                    const lines = originalContent.split(/\r?\n/)
                    if (!selectedDiagnostic) {
                      return lines.map((line, idx) => (
                        <div key={idx} className="flex items-start px-4 py-0.5">
                          <span className="w-8 text-[10px] text-slate-600 select-none text-right pr-3 font-mono shrink-0">
                            {idx + 1}
                          </span>
                          <pre className="whitespace-pre font-mono min-w-0 text-slate-400">
                            {line}
                          </pre>
                        </div>
                      ))
                    }

                    const targetStart = selectedDiagnostic.startOffset
                    const targetEnd = selectedDiagnostic.endOffset
                    const classification = selectedDiagnostic.classification

                    let lineBgClass = "bg-blue-500/5 border-l-2 border-blue-500/50"
                    let textHighlightClass = "bg-blue-500/20 text-blue-300 border border-blue-500/30 px-1 py-0.5 rounded font-bold font-mono"
                    let lineNumClass = "w-8 text-[10px] text-blue-500/40 select-none text-right pr-3 font-mono shrink-0"

                    if (classification === "UNTRUSTED") {
                      lineBgClass = "bg-red-500/5 border-l-2 border-red-500/50"
                      textHighlightClass = "bg-red-500/20 text-red-200 border border-red-500/30 px-1 py-0.5 rounded font-bold animate-pulse font-mono"
                      lineNumClass = "w-8 text-[10px] text-red-500/40 select-none text-right pr-3 font-mono shrink-0"
                    } else if (classification === "AMBIGUOUS") {
                      lineBgClass = "bg-amber-500/5 border-l-2 border-amber-500/50"
                      textHighlightClass = "bg-amber-500/20 text-amber-200 border border-amber-500/30 px-1 py-0.5 rounded font-bold font-mono"
                      lineNumClass = "w-8 text-[10px] text-amber-500/40 select-none text-right pr-3 font-mono shrink-0"
                    } else if (classification === "TRUSTED") {
                      lineBgClass = "bg-emerald-500/5 border-l-2 border-emerald-500/50"
                      textHighlightClass = "bg-emerald-500/20 text-emerald-300 border border-emerald-500/30 px-1 py-0.5 rounded font-bold font-mono"
                      lineNumClass = "w-8 text-[10px] text-emerald-500/40 select-none text-right pr-3 font-mono shrink-0"
                    }

                    let currentOffset = 0
                    return lines.map((line, idx) => {
                      const start = currentOffset
                      const end = currentOffset + line.length
                      currentOffset += line.length + 1 // +1 for the stripped \n character

                      const intersectStart = Math.max(start, targetStart)
                      const intersectEnd = Math.min(end, targetEnd)

                      if (intersectStart < intersectEnd) {
                        const colStart = intersectStart - start
                        const colEnd = intersectEnd - start
                        const before = line.substring(0, colStart)
                        const expr = line.substring(colStart, colEnd)
                        const after = line.substring(colEnd)

                        return (
                          <div key={idx} className={`flex items-start px-4 py-0.5 ${lineBgClass}`}>
                            <span className={lineNumClass}>
                              {idx + 1}
                            </span>
                            <pre className="whitespace-pre font-mono min-w-0 text-slate-200">
                              <span>{before}</span>
                              <span className={textHighlightClass}>
                                {expr}
                              </span>
                              <span>{after}</span>
                            </pre>
                          </div>
                        )
                      }

                      return (
                        <div key={idx} className="flex items-start px-4 py-0.5">
                          <span className="w-8 text-[10px] text-slate-600 select-none text-right pr-3 font-mono shrink-0">
                            {idx + 1}
                          </span>
                          <pre className="whitespace-pre font-mono min-w-0 text-slate-400">
                            {line}
                          </pre>
                        </div>
                      )
                    })
                  })()}
                </div>
              </div>

              {/* Right Column: Diagnostics Table */}
              <div className="w-[42%] bg-card border border-border rounded-2xl flex flex-col min-h-0 h-full shadow-sm">
                {/* Filter / Search Bar */}
                <div className="p-4 border-b border-border space-y-3 select-none shrink-0">
                  <div className="relative">
                    <Search className="absolute left-3 top-3 h-4 w-4 text-slate-500" />
                    <input
                      type="text"
                      value={searchQuery}
                      onChange={(e) => setSearchQuery(e.target.value)}
                      placeholder="Search by job ID or expression..."
                      className="w-full pl-9 pr-4 py-2 bg-zinc-950 border border-border rounded-lg text-xs text-slate-300 focus:outline-none focus:ring-1 focus:ring-emerald-500"
                    />
                  </div>

                  <div className="flex gap-4">
                    {/* Classification Filter */}
                    <div className="flex items-center space-x-2 text-xs flex-1">
                      <Filter className="h-3.5 w-3.5 text-slate-500" />
                      <select
                        value={filterClass}
                        onChange={(e) => setFilterClass(e.target.value)}
                        className="bg-zinc-950 border border-border rounded-lg p-2 text-[10px] text-slate-400 focus:outline-none w-full"
                      >
                        <option value="ALL">All Classifications</option>
                        <option value="UNTRUSTED">Untrusted</option>
                        <option value="TRUSTED">Trusted</option>
                        <option value="AMBIGUOUS">Ambiguous</option>
                      </select>
                    </div>

                    {/* Action Filter */}
                    <div className="flex items-center space-x-2 text-xs flex-1">
                      <Filter className="h-3.5 w-3.5 text-slate-500" />
                      <select
                        value={filterAction}
                        onChange={(e) => setFilterAction(e.target.value)}
                        className="bg-zinc-950 border border-border rounded-lg p-2 text-[10px] text-slate-400 focus:outline-none w-full"
                      >
                        <option value="ALL">All Actions</option>
                        <option value="PATCHED">Patched</option>
                        <option value="SKIPPED">Skipped</option>
                      </select>
                    </div>
                  </div>
                </div>

                {/* Table */}
                <div className="flex-1 overflow-auto">
                  <table className="w-full text-left border-collapse text-xs select-none">
                    <thead className="bg-zinc-900 border-b border-border sticky top-0 text-[10px] text-slate-500 uppercase tracking-wider font-mono">
                      <tr>
                        <th
                          onClick={() => toggleSort("job_id")}
                          className="p-3 pl-4 cursor-pointer hover:text-slate-300"
                        >
                          Job ID
                        </th>
                        <th
                          onClick={() => toggleSort("step")}
                          className="p-3 cursor-pointer hover:text-slate-300"
                        >
                          Step
                        </th>
                        <th className="p-3">Classification</th>
                        <th className="p-3">Action</th>
                        <th className="p-3 pr-4">Reason / Binding</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-border/60">
                      {filteredDiagnostics.length === 0 ? (
                        <tr>
                          <td colSpan={5} className="p-8 text-center text-slate-500 italic">
                            No matching diagnostics found.
                          </td>
                        </tr>
                      ) : (
                        filteredDiagnostics.map((entry) => {
                          const isSelected =
                            selectedDiagnostic !== null &&
                            selectedDiagnostic.job_id === entry.job_id &&
                            selectedDiagnostic.step === entry.step &&
                            selectedDiagnostic.startOffset === entry.startOffset &&
                            selectedDiagnostic.expression_text === entry.expression_text

                          const isUntrusted = entry.classification === "UNTRUSTED"
                          const isPatched = entry.action === "PATCHED"

                          return (
                            <tr
                              key={`${entry.job_id}-${entry.step}-${entry.startOffset}-${entry.expression_text}`}
                              onClick={() => setSelectedDiagnostic(entry)}
                              className={`hover:bg-accent/20 cursor-pointer transition-colors ${
                                isSelected
                                  ? "bg-accent/40 text-white font-semibold"
                                  : "text-slate-300"
                              }`}
                            >
                              <td className="p-3 pl-4 font-mono">
                                {entry.job_id}
                              </td>
                              <td className="p-3 font-mono">{entry.step}</td>
                              <td className="p-3">
                                <span
                                  className={`inline-flex items-center px-2 py-0.5 rounded-full text-[9px] font-semibold border ${
                                    isUntrusted
                                      ? "bg-red-500/10 text-red-500 border-red-500/20"
                                      : entry.classification === "TRUSTED"
                                      ? "bg-emerald-500/10 text-emerald-500 border-emerald-500/20"
                                      : "bg-amber-500/10 text-amber-500 border-amber-500/20"
                                  }`}
                                >
                                  {entry.classification}
                                </span>
                              </td>
                              <td className="p-3">
                                <span
                                  className={`inline-flex items-center px-2 py-0.5 rounded-full text-[9px] font-semibold border ${
                                    isPatched
                                      ? "bg-blue-500/10 text-blue-500 border-blue-500/20"
                                      : "bg-zinc-800 text-slate-400 border-zinc-700"
                                  }`}
                                >
                                  {entry.action}
                                </span>
                              </td>
                              <td className="p-3 pr-4 font-mono text-[10px] text-slate-500">
                                {isPatched ? (
                                  <span className="text-emerald-500">
                                    env: {entry.env_var_added}
                                  </span>
                                ) : (
                                  <span>{entry.reason}</span>
                                )}
                              </td>
                            </tr>
                          )
                        })
                      )}
                    </tbody>
                  </table>
                </div>

                {/* Bottom statistics detail banner */}
                {selectedDiagnostic && (
                  <div className="p-4 bg-zinc-900/40 border-t border-border space-y-2 text-xs font-mono shrink-0 select-text">
                    <div className="flex justify-between">
                      <span className="text-slate-500">Target Expression:</span>
                      <span className="text-slate-300 font-semibold">
                        {selectedDiagnostic.expression_text}
                      </span>
                    </div>
                    <div className="flex justify-between">
                      <span className="text-slate-500">Context Location:</span>
                      <span className="text-slate-300">
                        Offsets {selectedDiagnostic.start_offset}:{selectedDiagnostic.end_offset}{" "}
                        {selectedDiagnostic.startOffset !== undefined && (
                          <span className="text-slate-500">
                            (Absolute: {selectedDiagnostic.startOffset}:{selectedDiagnostic.endOffset})
                          </span>
                        )}{" "}
                        ({selectedDiagnostic.scalar_type} scalar)
                      </span>
                    </div>
                  </div>
                )}
              </div>
            </div>
          </div>
        )}
      </div>
    </div>
  )
}
export default Analyze
