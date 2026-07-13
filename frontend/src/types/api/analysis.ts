export interface DiagnosticEntry {
  file: string
  job_id: string
  step: number
  step_id: string | null
  action: "PATCHED" | "SKIPPED" | "NONE"
  reason:
    | "TRUSTED"
    | "PATCHED"
    | "BLOCK_SCALAR_OUT_OF_SCOPE"
    | "UNSUPPORTED_RUNNER"
    | "UNSUPPORTED_SHELL"
    | "NO_PATCH_REQUIRED"
    | "NO_EXPRESSIONS_FOUND"
    | "SYNTAX_ERROR"
    | "PARSER_FAILURE"
    | string
    | null
  env_var_added: string | null
  expression_text: string
  classification: "UNTRUSTED" | "TRUSTED" | "AMBIGUOUS" | "UNKNOWN"
  scalar_type: "block" | "plain"
  start_offset: number
  end_offset: number
  // Precise coordinate attributes for UI rendering and Monaco compatibility
  startOffset: number
  endOffset: number
  line: number
  column: number
  expressionLength: number
  stepIndex: number
  jobId: string
}

export interface AnalyzeMetrics {
  expression_count: number
  trusted_count: number
  untrusted_count: number
  bailout_count: number
  expressionCount: number
  trustedCount: number
  untrustedCount: number
  bailoutCount: number
}

export interface AnalysisApiResponse {
  file: string
  decision: "SAFE" | "REMEDIATE" | "BAILOUT"
  diagnostics: DiagnosticEntry[]
  metrics: AnalyzeMetrics
}
