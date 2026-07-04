export const StageStatus = {
  NOT_STARTED: "NOT_STARTED",
  PENDING: "PENDING",
  RUNNING: "RUNNING",
  COMPLETED: "COMPLETED",
  SKIPPED: "SKIPPED",
  BLOCKED: "BLOCKED",
  FAILED: "FAILED",
} as const

export type StageStatus = (typeof StageStatus)[keyof typeof StageStatus]


export interface StageExecution {
  stage: number
  name: string
  status: StageStatus
  duration_ms: number
  reason: string | null
  logs: string[]
}

export interface CompilerDecision {
  syntaxState: string
  analysisState: string
  transformationState: string
  verificationState: string
  reason: string | null
}

export interface PipelineMetrics {
  linesParsed: number
  stepsFound: number
  expressionsFound: number
  untrustedFound: number
  mutationsPlanned: number
  compilationTimeMs: number
  verificationTimeMs: number
}

export interface PipelineApiResponse {
  success: boolean
  stages: StageExecution[]
  decision: CompilerDecision
  metrics: PipelineMetrics
}
