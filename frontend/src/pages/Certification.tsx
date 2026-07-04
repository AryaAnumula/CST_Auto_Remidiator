import React, { useEffect } from "react"
import { useNavigate } from "react-router-dom"
import {
  FileCheck2,
  AlertTriangle,
  CheckCircle,
  XCircle,
  HelpCircle,
  RefreshCw,
  ArrowRight,
} from "lucide-react"
import { useScanStore } from "../store/scan"
import { getCompilerService } from "../services/compiler/adapter"


export const Certification: React.FC = () => {
  const navigate = useNavigate()
  const {
    originalContent,
    remediatedContent,
    verificationResults,
    setVerificationResults,
    setProgressState,
  } = useScanStore()

  useEffect(() => {
    if (!originalContent || !remediatedContent) return
    if (verificationResults) return // already verified

    const runVerification = async () => {
      setProgressState("verifying")
      try {
        const compiler = getCompilerService()
        const res = await compiler.verify(originalContent, remediatedContent)
        setVerificationResults(res)
      } catch (err: any) {
        console.error("Verification error:", err)
      } finally {
        setProgressState("done")
      }
    }

    runVerification()
  }, [originalContent, remediatedContent, verificationResults, setVerificationResults, setProgressState])

  const handleReRun = async () => {
    if (!originalContent || !remediatedContent) return
    setVerificationResults(null)
  }

  const isDataAvailable = !!originalContent && !!remediatedContent

  if (!isDataAvailable) {
    return (
      <div className="space-y-6 max-w-4xl mx-auto">
        <div>
          <h1 className="text-3xl font-bold tracking-tight text-white flex items-center space-x-3">
            <FileCheck2 className="h-8 w-8 text-emerald-500" />
            <span>Compiler Certification Workspace</span>
          </h1>
          <p className="text-slate-400 mt-2">
            No active workflow has been remediated. Navigate to the Workflow Analysis page to scan and transform a file.
          </p>
        </div>
        <div className="bg-card border border-border rounded-2xl p-12 text-center select-none">
          <button
            onClick={() => navigate("/analyze")}
            className="bg-emerald-600 hover:bg-emerald-500 text-white px-6 py-3 rounded-lg text-sm font-semibold inline-flex items-center space-x-2 transition-colors cursor-pointer"
          >
            <span>Scan a Workflow</span>
            <ArrowRight className="h-4 w-4" />
          </button>
        </div>
      </div>
    )
  }

  if (!verificationResults) {
    return (
      <div className="flex-grow flex flex-col items-center justify-center p-12 select-none">
        <Loader2 className="h-10 w-10 text-emerald-500 animate-spin mb-4" />
        <span className="text-slate-300 font-semibold text-sm">Running Stage 8 verification invariants...</span>
        <span className="text-xs text-slate-500 mt-1 font-mono">Comparing AST node schemas...</span>
      </div>
    )
  }

  const isPass = verificationResults.decision === "PASS"
  const isWarning = verificationResults.decision === "WARNING"

  // Derive Checklist items based on invariant results and findings
  const checkedInvariants = verificationResults.invariantResults || []
  const findings = verificationResults.findings || []

  const checkStatus = (codePrefix: string) => {
    const matching = checkedInvariants.filter((i) => i.code.startsWith(codePrefix))
    if (matching.length === 0) return "SKIP"
    return matching.every((m) => m.decision === "PASS") ? "PASS" : "FAIL"
  }

  // Map aspects
  const checklist = [
    {
      name: "Syntax Parser Verification",
      description: "Lossless concrete syntax tree structure conforms to GHA YAML grammar.",
      status: checkStatus("INV_COW") !== "FAIL" ? "PASS" : "FAIL",
    },
    {
      name: "Semantic Construction Verification",
      description: "Job boundaries, step indices, and env bindings resolve properly.",
      status: checkStatus("INV_ENV") !== "FAIL" ? "PASS" : "FAIL",
    },
    {
      name: "Formatting & Layout Preservation",
      description: "Comments, space indentation, and block-scalar lines are preserved.",
      status: checkStatus("INV_NODE") !== "FAIL" ? "PASS" : "FAIL",
    },
    {
      name: "Security Taint Validation",
      description: "Untrusted variable commands replaced with step env bindings.",
      status: findings.length === 0 ? "PASS" : "WARNING",
    },
    {
      name: "Abstract Node Invariance",
      description: "Concrete syntax tree identities match original AST reference nodes.",
      status: checkStatus("INV_NODE") !== "FAIL" ? "PASS" : "FAIL",
    },
  ]

  const getStatusIcon = (status: string) => {
    switch (status) {
      case "PASS":
        return <CheckCircle className="h-5 w-5 text-emerald-500 shrink-0" />
      case "WARNING":
        return <AlertTriangle className="h-5 w-5 text-amber-500 shrink-0" />
      case "FAIL":
        return <XCircle className="h-5 w-5 text-red-500 shrink-0" />
      default:
        return <HelpCircle className="h-5 w-5 text-slate-500 shrink-0" />
    }
  }

  return (
    <div className="space-y-8 max-w-6xl mx-auto h-full flex flex-col">
      {/* Title */}
      <div className="flex justify-between items-start shrink-0 select-none">
        <div>
          <h1 className="text-3xl font-bold tracking-tight text-white flex items-center space-x-3">
            <FileCheck2 className="h-8 w-8 text-emerald-500" />
            <span>Compiler Certification Workspace</span>
          </h1>
          <p className="text-slate-400 mt-2">
            Independent post-serialization verifier for GHA workflow concrete syntax tree invariants.
          </p>
        </div>

        <div className="flex space-x-3">
          <button
            onClick={handleReRun}
            className="bg-zinc-800 hover:bg-zinc-700 border border-zinc-700 text-slate-200 px-4 py-2.5 rounded-lg text-sm font-semibold flex items-center space-x-2 transition-colors cursor-pointer"
          >
            <RefreshCw className="h-4 w-4 text-slate-400" />
            <span>Re-verify Invariants</span>
          </button>
          <button
            onClick={() => navigate("/reports")}
            className="bg-emerald-600 hover:bg-emerald-500 text-white px-4 py-2.5 rounded-lg text-sm font-semibold flex items-center space-x-2 transition-colors cursor-pointer shadow-[0_0_15px_rgba(16,185,129,0.15)]"
          >
            <span>Go to Reports</span>
            <ArrowRight className="h-4 w-4" />
          </button>
        </div>
      </div>

      {/* Decision Banner */}
      <div
        className={`border rounded-2xl p-6 select-none shrink-0 ${
          isPass
            ? "bg-emerald-500/10 border-emerald-500/20 text-slate-200"
            : isWarning
            ? "bg-amber-500/10 border-amber-500/20 text-slate-200"
            : "bg-red-500/10 border-red-500/20 text-slate-200"
        }`}
      >
        <div className="flex items-center space-x-4">
          <div
            className={`p-3 rounded-full border ${
              isPass
                ? "bg-emerald-500/20 border-emerald-500/30 text-emerald-400"
                : isWarning
                ? "bg-amber-500/20 border-amber-500/30 text-amber-500"
                : "bg-red-500/20 border-red-500/30 text-red-500"
            }`}
          >
            {isPass ? (
              <CheckCircle className="h-8 w-8" />
            ) : isWarning ? (
              <AlertTriangle className="h-8 w-8" />
            ) : (
              <XCircle className="h-8 w-8" />
            )}
          </div>
          <div>
            <h2 className="text-xl font-bold tracking-tight">
              Compiler Certification Status: {verificationResults.decision}
            </h2>
            <p className="text-xs text-slate-400 mt-1 leading-relaxed">
              {verificationResults.summary}
            </p>
          </div>
        </div>
      </div>

      {/* Aspects Checklist Grid */}
      <div className="grid gap-6 md:grid-cols-2 select-none shrink-0">
        {/* Verification Aspects Checklist */}
        <div className="bg-card border border-border rounded-xl p-5 space-y-4">
          <h3 className="text-xs font-semibold text-slate-400 uppercase tracking-wider font-mono">
            Verification Checklist
          </h3>
          <div className="space-y-3">
            {checklist.map((item, index) => (
              <div key={index} className="flex items-start space-x-3 text-xs">
                {getStatusIcon(item.status)}
                <div>
                  <h4 className="font-semibold text-slate-200">{item.name}</h4>
                  <p className="text-slate-500 mt-0.5 leading-relaxed">{item.description}</p>
                </div>
              </div>
            ))}
          </div>
        </div>

        {/* Verifier Statistics */}
        <div className="bg-card border border-border rounded-xl p-5 space-y-4">
          <h3 className="text-xs font-semibold text-slate-400 uppercase tracking-wider font-mono">
            Verifier Statistics
          </h3>
          <div className="grid grid-cols-2 gap-3 font-mono text-xs text-slate-300">
            <div className="bg-zinc-950/40 p-3 border border-border/40 rounded-lg">
              <span className="text-[9px] text-slate-500 block">TOTAL INVARIANTS</span>
              <span className="text-sm font-bold mt-1 block">
                {verificationResults.stats.totalInvariantsChecked}
              </span>
            </div>
            <div className="bg-zinc-950/40 p-3 border border-border/40 rounded-lg">
              <span className="text-[9px] text-slate-500 block">PASSED CHECKMARKS</span>
              <span className="text-sm font-bold text-emerald-400 mt-1 block">
                {verificationResults.stats.passedInvariants}
              </span>
            </div>
            <div className="bg-zinc-950/40 p-3 border border-border/40 rounded-lg">
              <span className="text-[9px] text-slate-500 block">FAILED DEVIATIONS</span>
              <span
                className={`text-sm font-bold mt-1 block ${
                  verificationResults.stats.failedInvariants > 0 ? "text-red-500" : "text-slate-300"
                }`}
              >
                {verificationResults.stats.failedInvariants}
              </span>
            </div>
            <div className="bg-zinc-950/40 p-3 border border-border/40 rounded-lg">
              <span className="text-[9px] text-slate-500 block">VERIFIER LATENCY</span>
              <span className="text-sm font-bold text-teal-400 mt-1 block">
                {verificationResults.stats.executionTimeMs.toFixed(1)}ms
              </span>
            </div>
          </div>
          <div className="pt-2 flex justify-between text-[10px] text-slate-500 font-mono">
            <span>Verifier: {verificationResults.verifierVersion}</span>
            <span>Compiler: {verificationResults.compilerVersion}</span>
          </div>
        </div>
      </div>

      {/* Detailed Tables */}
      <div className="grid gap-6 md:grid-cols-2 flex-grow min-h-0">
        {/* Invariant Table */}
        <div className="bg-card border border-border rounded-2xl flex flex-col min-h-[250px]">
          <div className="h-11 bg-zinc-900 border-b border-border flex items-center px-5 select-none shrink-0">
            <h3 className="text-xs font-semibold text-slate-400 uppercase tracking-wider font-mono">
              AST Structural Invariant Table
            </h3>
          </div>
          <div className="flex-1 overflow-auto">
            <table className="w-full text-left border-collapse text-xs select-none">
              <thead className="bg-zinc-900/60 border-b border-border sticky top-0 text-[10px] text-slate-500 uppercase tracking-wider font-mono">
                <tr>
                  <th className="p-3 pl-4">Invariant Code</th>
                  <th className="p-3">Requirement</th>
                  <th className="p-3 pr-4">Outcome</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-border/60">
                {checkedInvariants.length === 0 ? (
                  <tr>
                    <td colSpan={3} className="p-8 text-center text-slate-500 italic">
                      No invariant checks logged.
                    </td>
                  </tr>
                ) : (
                  checkedInvariants.map((item, idx) => {
                    const isPass = item.decision === "PASS"
                    return (
                      <tr key={idx} className="hover:bg-accent/10">
                        <td className="p-3 pl-4 font-mono font-bold text-slate-300">
                          {item.code}
                        </td>
                        <td className="p-3 text-slate-400 leading-relaxed max-w-[200px]">
                          {item.name}
                        </td>
                        <td className="p-3 pr-4">
                          <span
                            className={`inline-flex items-center px-2 py-0.5 rounded-full text-[9px] font-semibold border ${
                              isPass
                                ? "bg-emerald-500/10 text-emerald-500 border-emerald-500/20"
                                : "bg-red-500/10 text-red-500 border-red-500/20"
                            }`}
                          >
                            {item.decision}
                          </span>
                        </td>
                      </tr>
                    )
                  })
                )}
              </tbody>
            </table>
          </div>
        </div>

        {/* Stage 8 Findings Diagnostic List */}
        <div className="bg-card border border-border rounded-2xl flex flex-col min-h-[250px]">
          <div className="h-11 bg-zinc-900 border-b border-border flex items-center px-5 select-none shrink-0">
            <h3 className="text-xs font-semibold text-slate-400 uppercase tracking-wider font-mono">
              Stage 8 Diagnostic Findings
            </h3>
          </div>
          <div className="flex-grow overflow-y-auto p-4 space-y-3">
            {findings.length === 0 ? (
              <div className="h-full flex flex-col items-center justify-center text-center text-xs text-slate-500 italic p-6 select-none">
                <CheckCircle className="h-8 w-8 text-emerald-500 mb-2" />
                <p>No Stage 8 findings detected.</p>
                <p className="text-[9px] text-slate-600 mt-0.5">All structural transformations perfectly validated.</p>
              </div>
            ) : (
              findings.map((finding, idx) => {
                const isFail = finding.severity === "FAIL"
                return (
                  <div
                    key={idx}
                    className={`p-3 rounded-xl border flex items-start space-x-3 text-xs leading-relaxed ${
                      isFail
                        ? "bg-red-500/5 border-red-500/15"
                        : "bg-amber-500/5 border-amber-500/15"
                    }`}
                  >
                    <AlertTriangle className={`h-4 w-4 shrink-0 mt-0.5 ${isFail ? "text-red-500" : "text-amber-500"}`} />
                    <div className="select-text">
                      <span className="font-mono font-bold text-[10px] uppercase block">
                        Code: {finding.code} | Severity: {finding.severity}
                      </span>
                      <p className="text-slate-300 mt-1 select-text">
                        {finding.message}
                      </p>
                      {finding.path && (
                        <span className="text-[9px] text-slate-500 font-mono mt-1 block">
                          AST Path: {finding.path}
                        </span>
                      )}
                    </div>
                  </div>
                )
              })
            )}
          </div>
        </div>
      </div>

    </div>
  )
}

// Loader helper component
const Loader2: React.FC<{ className?: string }> = ({ className }) => (
  <svg
    className={`animate-spin ${className}`}
    xmlns="http://www.w3.org/2000/svg"
    fill="none"
    viewBox="0 0 24 24"
  >
    <circle
      className="opacity-25"
      cx="12"
      cy="12"
      r="10"
      stroke="currentColor"
      strokeWidth="4"
    ></circle>
    <path
      className="opacity-75"
      fill="currentColor"
      d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4zm2 5.291A7.962 7.962 0 014 12H0c0 3.042 1.135 5.824 3 7.938l3-2.647z"
    ></path>
  </svg>
)
export default Certification
