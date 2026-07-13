import type { Diagnostic } from "./compiler"

export type TrustLevel = "TRUSTED" | "UNTRUSTED" | "MIXED" | "UNKNOWN"

export type SourceKind =
  | "GitHub Context"
  | "Environment"
  | "Secret"
  | "Matrix"
  | "Needs"
  | "Inputs"
  | "Vars"
  | "Literal"
  | "Unknown"

export type SinkKind = "RUN_COMMAND" | "ENV_ASSIGNMENT" | "NONE"

export type AnalysisDecision = "SAFE" | "REMEDIATE" | "BAILOUT" | "SKIP"

export interface ExpressionClassification {
  stableExpressionId: string
  expressionText: string
  expressionBody: string
  trustLevel: TrustLevel
  sourceKind: SourceKind
  sinkKind: SinkKind
  decision: AnalysisDecision
  bailoutReason?: string
  diagnostics: Diagnostic[]
}

export interface AnalysisResponse {
  file: string
  decision: AnalysisDecision
  classifications: ExpressionClassification[]
  diagnostics: Diagnostic[]
  summary: {
    totalExpressions: number
    untrustedCount: number
    needsRemediationCount: number
    bailoutCount: number
  }
}
