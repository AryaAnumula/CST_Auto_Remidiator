export type StageStatus = "pending" | "running" | "completed" | "failed" | "skipped"

export interface PipelineStage {
  id: number
  name: string
  description: string
  status: StageStatus
  durationMs?: number
  logs?: string[]
}

export interface PipelineResponse {
  success: boolean
  stages: PipelineStage[]
  metrics?: {
    totalDurationMs: number
    nodesParsed: number
  }
}
