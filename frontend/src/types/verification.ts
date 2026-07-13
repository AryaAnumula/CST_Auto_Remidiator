export type VerificationDecision = "PASS" | "FAIL" | "WARNING" | "SKIP"

export interface InvariantResult {
  code: string // INV-IDEM, etc.
  name: string
  decision: VerificationDecision
  details?: string
}

export interface VerificationFinding {
  code: string // VER001 - VER012
  severity: VerificationDecision
  message: string
  path?: string
}

export interface VerificationResponse {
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
}
