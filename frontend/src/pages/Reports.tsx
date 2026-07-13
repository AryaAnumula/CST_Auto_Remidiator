import React from "react"
import { useNavigate } from "react-router-dom"
import { useScanStore } from "../store/scan"
import { usePipelineStore } from "../store/pipeline"
import {
  FileText,
  Download,
  Database,
  ArrowRight,
  ShieldCheck,
  FileCode,
  CheckCircle,
} from "lucide-react"

export const Reports: React.FC = () => {
  const navigate = useNavigate()
  const {
    originalContent,
    remediatedContent,
    analysisResults,
    remediationResults,
    verificationResults,
  } = useScanStore()
  const { stages, metrics } = usePipelineStore()

  const isDataAvailable = !!originalContent

  const triggerDownload = (filename: string, content: string, type: string) => {
    const element = document.createElement("a")
    const file = new Blob([content], { type })
    element.href = URL.createObjectURL(file)
    element.download = filename
    document.body.appendChild(element)
    element.click()
    document.body.removeChild(element)
  }

  const handleDownloadAnalysis = () => {
    if (!analysisResults) return
    triggerDownload(
      "analysis_report.json",
      JSON.stringify(analysisResults, null, 2),
      "application/json"
    )
  }

  const handleDownloadVerification = () => {
    if (!verificationResults) return
    triggerDownload(
      "verification_report.json",
      JSON.stringify(verificationResults, null, 2),
      "application/json"
    )
  }

  const handleDownloadRemediation = () => {
    if (!remediatedContent) return
    triggerDownload("remediated_workflow.yml", remediatedContent, "text/yaml")
  }

  const handleDownloadDiff = () => {
    if (!remediationResults?.diff_summary) return
    triggerDownload(
      "remediation_diff.txt",
      remediationResults.diff_summary,
      "text/plain"
    )
  }

  const handleDownloadPipeline = () => {
    if (stages.length === 0) return
    const timelineData = stages.map((s) => ({
      stage: s.stage,
      name: s.name,
      status: s.status,
      durationMs: s.duration_ms,
      reason: s.reason,
      logs: s.logs,
    }))
    triggerDownload(
      "pipeline_timeline.json",
      JSON.stringify({ timeline: timelineData, metrics }, null, 2),
      "application/json"
    )
  }

  const handleDownloadBundle = () => {
    if (!isDataAvailable) return
    const bundle = {
      timestamp: new Date().toISOString(),
      originalYaml: originalContent,
      remediatedYaml: remediatedContent || "N/A",
      analysisReport: analysisResults || null,
      remediationReport: remediationResults || null,
      verificationReport: verificationResults || null,
      pipeline: {
        stages: stages.map((s) => ({
          stage: s.stage,
          name: s.name,
          status: s.status,
          durationMs: s.duration_ms,
        })),
        metrics,
      },
    }
    triggerDownload(
      "cst_remediation_bundle.json",
      JSON.stringify(bundle, null, 2),
      "application/json"
    )
  }

  if (!isDataAvailable) {
    return (
      <div className="space-y-6 max-w-4xl mx-auto">
        <div>
          <h1 className="text-3xl font-bold tracking-tight text-white flex items-center space-x-3">
            <FileText className="h-8 w-8 text-emerald-500" />
            <span>Export Reports</span>
          </h1>
          <p className="text-slate-400 mt-2">
            Export analysis results, verification reports, and remediated workflows.
          </p>
        </div>
        <div className="bg-card border border-border rounded-2xl p-12 text-center select-none">
          <p className="text-slate-400 mb-6">
            No workflow has been analyzed yet. Upload a GHA workflow YAML to begin generating reports.
          </p>
          <button
            onClick={() => navigate("/analyze")}
            className="bg-emerald-600 hover:bg-emerald-500 text-white px-6 py-3 rounded-lg text-sm font-semibold inline-flex items-center space-x-2 transition-colors cursor-pointer"
          >
            <span>Analyze a Workflow</span>
            <ArrowRight className="h-4 w-4" />
          </button>
        </div>
      </div>
    )
  }

  return (
    <div className="space-y-8 max-w-5xl mx-auto h-full flex flex-col">
      {/* Header */}
      <div className="flex justify-between items-start select-none">
        <div>
          <h1 className="text-3xl font-bold tracking-tight text-white flex items-center space-x-3">
            <FileText className="h-8 w-8 text-emerald-500" />
            <span>Export Reports</span>
          </h1>
          <p className="text-slate-400 mt-2">
            Download verified analysis reports, remediated workflows, and pipeline traces.
          </p>
        </div>

        <button
          onClick={handleDownloadBundle}
          className="bg-emerald-600 hover:bg-emerald-500 text-white px-5 py-2.5 rounded-lg text-sm font-semibold flex items-center space-x-2 transition-all cursor-pointer shadow-[0_0_15px_rgba(16,185,129,0.15)]"
        >
          <Database className="h-4 w-4" />
          <span>Download Full Bundle</span>
        </button>
      </div>

      <div className="grid gap-6 md:grid-cols-2 lg:grid-cols-3 select-none">
        {/* Card 1: Analysis Report */}
        <div className="bg-card border border-border rounded-xl p-5 flex flex-col justify-between space-y-4">
          <div>
            <div className="bg-primary/10 border border-primary/20 p-2 rounded-lg text-primary w-fit">
              <FileCode className="h-5 w-5 text-emerald-400" />
            </div>
            <h3 className="font-semibold text-slate-200 mt-3 text-sm">Security Analysis Report</h3>
            <p className="text-xs text-slate-500 mt-1 leading-relaxed">
              Vulnerability sink audit log. Includes job metadata, command positions, shell details, and safety decisions.
            </p>
          </div>
          <button
            disabled={!analysisResults}
            onClick={handleDownloadAnalysis}
            className="w-full bg-zinc-800 disabled:opacity-50 hover:bg-zinc-700 text-slate-200 py-2 rounded-lg text-xs font-semibold flex items-center justify-center space-x-2 border border-zinc-700 transition-colors cursor-pointer"
          >
            <Download className="h-3.5 w-3.5" />
            <span>Export Analysis JSON</span>
          </button>
        </div>

        {/* Card 2: Verification Invariants Report */}
        <div className="bg-card border border-border rounded-xl p-5 flex flex-col justify-between space-y-4">
          <div>
            <div className="bg-primary/10 border border-primary/20 p-2 rounded-lg text-primary w-fit">
              <ShieldCheck className="h-5 w-5 text-emerald-400" />
            </div>
            <h3 className="font-semibold text-slate-200 mt-3 text-sm">Verification Report</h3>
            <p className="text-xs text-slate-500 mt-1 leading-relaxed">
              Stage 8 post-serialization invariance evaluations. Includes abstract node comparisons and format audits.
            </p>
          </div>
          <button
            disabled={!verificationResults}
            onClick={handleDownloadVerification}
            className="w-full bg-zinc-800 disabled:opacity-50 hover:bg-zinc-700 text-slate-200 py-2 rounded-lg text-xs font-semibold flex items-center justify-center space-x-2 border border-zinc-700 transition-colors cursor-pointer"
          >
            <Download className="h-3.5 w-3.5" />
            <span>Export Verification JSON</span>
          </button>
        </div>

        {/* Card 3: Remediation YAML */}
        <div className="bg-card border border-border rounded-xl p-5 flex flex-col justify-between space-y-4">
          <div>
            <div className="bg-primary/10 border border-primary/20 p-2 rounded-lg text-primary w-fit">
              <CheckCircle className="h-5 w-5 text-emerald-400" />
            </div>
            <h3 className="font-semibold text-slate-200 mt-3 text-sm">Remediated Workflow YAML</h3>
            <p className="text-xs text-slate-500 mt-1 leading-relaxed">
              The modified GHA workflow. Preserves original indentation, structure, spacing, and comment layout.
            </p>
          </div>
          <button
            disabled={!remediatedContent}
            onClick={handleDownloadRemediation}
            className="w-full bg-emerald-600/10 hover:bg-emerald-600/20 text-emerald-400 py-2 rounded-lg text-xs font-semibold flex items-center justify-center space-x-2 border border-emerald-500/20 transition-colors cursor-pointer"
          >
            <Download className="h-3.5 w-3.5" />
            <span>Download Remediated YAML</span>
          </button>
        </div>

        {/* Card 4: Unified Diff */}
        <div className="bg-card border border-border rounded-xl p-5 flex flex-col justify-between space-y-4">
          <div>
            <div className="bg-primary/10 border border-primary/20 p-2 rounded-lg text-primary w-fit">
              <FileText className="h-5 w-5 text-emerald-400" />
            </div>
            <h3 className="font-semibold text-slate-200 mt-3 text-sm">Unified Diff Summary</h3>
            <p className="text-xs text-slate-500 mt-1 leading-relaxed">
              Standardized unified diff representing the concrete additions and deletions made to command lines.
            </p>
          </div>
          <button
            disabled={!remediationResults?.diff_summary}
            onClick={handleDownloadDiff}
            className="w-full bg-zinc-800 disabled:opacity-50 hover:bg-zinc-700 text-slate-200 py-2 rounded-lg text-xs font-semibold flex items-center justify-center space-x-2 border border-zinc-700 transition-colors cursor-pointer"
          >
            <Download className="h-3.5 w-3.5" />
            <span>Export Unified Diff</span>
          </button>
        </div>

        {/* Card 5: Pipeline Timeline Trace */}
        <div className="bg-card border border-border rounded-xl p-5 flex flex-col justify-between space-y-4">
          <div>
            <div className="bg-primary/10 border border-primary/20 p-2 rounded-lg text-primary w-fit">
              <Database className="h-5 w-5 text-emerald-400" />
            </div>
            <h3 className="font-semibold text-slate-200 mt-3 text-sm">Compiler Pipeline Trace</h3>
            <p className="text-xs text-slate-500 mt-1 leading-relaxed">
              Chronological trace of compile Stages 1–8. Includes log arrays, execution latency, and success flags.
            </p>
          </div>
          <button
            disabled={stages.length === 0}
            onClick={handleDownloadPipeline}
            className="w-full bg-zinc-800 disabled:opacity-50 hover:bg-zinc-700 text-slate-200 py-2 rounded-lg text-xs font-semibold flex items-center justify-center space-x-2 border border-zinc-700 transition-colors cursor-pointer"
          >
            <Download className="h-3.5 w-3.5" />
            <span>Export Pipeline Trace</span>
          </button>
        </div>
      </div>

      {/* Summary Stats */}
      <div className="bg-zinc-950 border border-border rounded-2xl p-6 select-text">
        <h3 className="text-xs font-semibold text-slate-400 uppercase tracking-wider font-mono">
          Analysis Summary
        </h3>
        <div className="grid grid-cols-2 md:grid-cols-4 gap-4 mt-4 font-mono text-xs text-slate-300">
          <div>
            <span className="text-[10px] text-slate-500 block">EXPRESSIONS FOUND</span>
            <span className="font-bold">{metrics.expressionsFound}</span>
          </div>
          <div>
            <span className="text-[10px] text-slate-500 block">UNTRUSTED SINKS</span>
            <span className="font-bold">{metrics.untrustedFound}</span>
          </div>
          <div>
            <span className="text-[10px] text-slate-500 block">MUTATIONS APPLIED</span>
            <span className="font-bold text-emerald-400">{metrics.mutationsPlanned}</span>
          </div>
          <div>
            <span className="text-[10px] text-slate-500 block">VERIFICATION STATE</span>
            <span className="font-bold text-emerald-400">
              {verificationResults?.decision || "NOT_VERIFIED"}
            </span>
          </div>
        </div>
      </div>
    </div>
  )
}
export default Reports
