export type VerificationDecision = "PASS" | "FAIL" | "WARNING" | "SKIP"

export interface InvariantResult {
  code: string
  name: string
  decision: VerificationDecision
  details?: string
}

export interface VerificationFinding {
  code: string
  severity: VerificationDecision
  message: string
  path?: string
}

export interface VerifyApiResponse {
  decision: VerificationDecision
  findings: VerificationFinding[]
  invariantResults: InvariantResult[]
  stats: {
    totalInvariantsChecked: number
    passedInvariants: number
    failedInvariants: number
    executionTimeMs: number
  }
  summary: string
  compilerVersion: string
  verifierVersion: string
}
