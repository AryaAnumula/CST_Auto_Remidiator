import { create } from "zustand"
import type { StageExecution, CompilerDecision, PipelineMetrics } from "../types/api/pipeline"
import type { DiagnosticEntry } from "../types/api/analysis"
import { getCompilerService } from "../services/compiler/adapter"

interface PipelineState {
  stages: StageExecution[]
  isRunning: boolean
  isComplete: boolean
  logs: string[]
  metrics: PipelineMetrics
  decision: CompilerDecision | null
  setStages: (stages: StageExecution[]) => void
  addLog: (log: string) => void
  startSimulation: (
    fileName: string,
    fileContent: string,
    diagnostics: DiagnosticEntry[],
    onComplete?: () => void
  ) => Promise<void>
  resetPipeline: () => void
}

const initialStages: StageExecution[] = [
  {
    stage: 1,
    name: "Ingest & Parse",
    status: "NOT_STARTED",
    duration_ms: 0,
    reason: null,
    logs: [],
  },
  {
    stage: 2,
    name: "Concrete Syntax Tree",
    status: "NOT_STARTED",
    duration_ms: 0,
    reason: null,
    logs: [],
  },
  {
    stage: 3,
    name: "Semantic Reconstruction",
    status: "NOT_STARTED",
    duration_ms: 0,
    reason: null,
    logs: [],
  },
  {
    stage: 4,
    name: "Metadata Resolution",
    status: "NOT_STARTED",
    duration_ms: 0,
    reason: null,
    logs: [],
  },
  {
    stage: 5,
    name: "Security Analysis",
    status: "NOT_STARTED",
    duration_ms: 0,
    reason: null,
    logs: [],
  },
  {
    stage: 6,
    name: "Copy-on-Write Transformation",
    status: "NOT_STARTED",
    duration_ms: 0,
    reason: null,
    logs: [],
  },
  {
    stage: 7,
    name: "Serializer",
    status: "NOT_STARTED",
    duration_ms: 0,
    reason: null,
    logs: [],
  },
  {
    stage: 8,
    name: "Verification & Certification",
    status: "NOT_STARTED",
    duration_ms: 0,
    reason: null,
    logs: [],
  },
]

export const usePipelineStore = create<PipelineState>((set, get) => ({
  stages: initialStages,
  isRunning: false,
  isComplete: false,
  logs: [],
  metrics: {
    linesParsed: 0,
    stepsFound: 0,
    expressionsFound: 0,
    untrustedFound: 0,
    mutationsPlanned: 0,
    compilationTimeMs: 0,
    verificationTimeMs: 0,
  },
  decision: null,
  setStages: (stages) => set({ stages }),
  addLog: (log) => set((state) => ({ logs: [...state.logs, log] })),
  resetPipeline: () =>
    set({
      stages: initialStages.map((s) => ({
        ...s,
        status: "NOT_STARTED",
        duration_ms: 0,
      })),
      isRunning: false,
      isComplete: false,
      logs: [],
      metrics: {
        linesParsed: 0,
        stepsFound: 0,
        expressionsFound: 0,
        untrustedFound: 0,
        mutationsPlanned: 0,
        compilationTimeMs: 0,
        verificationTimeMs: 0,
      },
      decision: null,
    }),
  startSimulation: async (fileName, fileContent, diagnostics, onComplete) => {
    void diagnostics
    get().resetPipeline()
    set({ isRunning: true })

    get().addLog(
      `[INFO] Initiating dynamic compiler trace: '${fileName}'`
    )

    try {
      const service = getCompilerService()
      const pipelineResponse = await service.pipeline(fileContent, fileName)
      const targetStages = pipelineResponse.stages

      const runStage = async (stageIdx: number) => {
        const targetStage = targetStages[stageIdx]
        if (!targetStage) {
          set({
            isRunning: false,
            isComplete: true,
            metrics: pipelineResponse.metrics,
            decision: pipelineResponse.decision,
          })
          if (pipelineResponse.success) {
            get().addLog(`[SUCCESS] Pipeline certified. All Stage 8 invariants satisfied.`)
          } else {
            get().addLog(`[ERROR] Compilation aborted due to upstream failures.`)
          }
          if (onComplete) onComplete()
          return
        }

        // Handle blocked/gated upstream status
        if (stageIdx > 0 && targetStages[stageIdx - 1].status === "FAILED") {
          set((state) => ({
            stages: state.stages.map((s, idx) =>
              idx === stageIdx ? { ...s, status: "BLOCKED" } : s
            ),
          }))
          get().addLog(
            `[WARN] Stage ${targetStage.stage}: Skipped (Aborted upstream).`
          )
          await new Promise((r) => setTimeout(r, 100))
          runStage(stageIdx + 1)
          return
        }

        // Set status to RUNNING (unless SKIPPED)
        set((state) => ({
          stages: state.stages.map((s, idx) =>
            idx === stageIdx
              ? {
                  ...s,
                  status: targetStage.status === "SKIPPED" ? "SKIPPED" : "RUNNING",
                }
              : s
          ),
        }))

        if (targetStage.status === "SKIPPED") {
          get().addLog(
            `[INFO] Stage ${targetStage.stage}: Skipped (${targetStage.reason}).`
          )
          await new Promise((r) => setTimeout(r, 150))
          runStage(stageIdx + 1)
          return
        }

        get().addLog(`[INFO] Stage ${targetStage.stage}: ${targetStage.name} ...`)

        // Animate using the exact backend duration with a minimum threshold
        const delay = Math.max(targetStage.duration_ms, 180)
        await new Promise((r) => setTimeout(r, delay))

        // Write stage logs
        targetStage.logs.forEach((l) => {
          if (l.includes("vulnerability found") || l.includes("WARN") || l.includes("Finding:")) {
            get().addLog(`[WARN] ${l}`)
          } else if (l.includes("error") || l.includes("Error") || l.includes("failed")) {
            get().addLog(`[ERROR] ${l}`)
          } else {
            get().addLog(`[INFO] ${l}`)
          }
        })

        // Set final completed status
        set((state) => ({
          stages: state.stages.map((s, idx) =>
            idx === stageIdx
              ? {
                  ...s,
                  status: targetStage.status,
                  duration_ms: targetStage.duration_ms,
                  reason: targetStage.reason,
                  logs: targetStage.logs,
                }
              : s
          ),
        }))

        runStage(stageIdx + 1)
      }

      await runStage(0)
    } catch (err: any) {
      set({
        isRunning: false,
        isComplete: true,
        logs: [`[ERROR] Pipeline run failed: ${err.message || err}`],
      })
    }
  },
}))
export default usePipelineStore
