export interface SourceSpan {
  line: number
  column: number
}

export interface Diagnostic {
  code: string
  message: string
  span: SourceSpan | null
  level: "error" | "warning" | "info"
}

export interface CompilerMetrics {
  astNodesParsed: number
  expressionsFound: number
  trustedContexts: number
  untrustedContexts: number
  mutationsPlanned: number
  mutationsApplied: number
  compilationTimeMs: number
  verificationTimeMs: number
  securityDecision: "SAFE" | "REMEDIATED" | "BAILOUT"
  compilerVersion: string
}
