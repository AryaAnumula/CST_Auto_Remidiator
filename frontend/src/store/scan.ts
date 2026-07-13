import { create } from "zustand"
import type {
  AnalysisApiResponse,
  DiagnosticEntry,
} from "../types/api/analysis"
import type { RemediateResponse } from "../services/api/remediate"
import type { VerifyApiResponse } from "../types/api/verify"

export interface FileHistoryEntry {
  name: string
  content: string
  timestamp: string
}

interface ScanState {
  originalContent: string
  remediatedContent: string
  analysisResults: AnalysisApiResponse | null
  remediationResults: RemediateResponse | null
  verificationResults: VerifyApiResponse | null
  selectedDiagnostic: DiagnosticEntry | null
  jobQueueState: "idle" | "queued" | "running" | "finished" | "failed"
  progressState: "idle" | "uploading" | "analyzing" | "transforming" | "verifying" | "done"
  fileHistory: FileHistoryEntry[]
  remediateScrollTop: number
  setOriginalContent: (content: string) => void
  setRemediatedContent: (content: string) => void
  setAnalysisResults: (results: AnalysisApiResponse | null) => void
  setRemediationResults: (results: RemediateResponse | null) => void
  setVerificationResults: (results: VerifyApiResponse | null) => void
  setSelectedDiagnostic: (diagnostic: DiagnosticEntry | null) => void
  setJobQueueState: (state: "idle" | "queued" | "running" | "finished" | "failed") => void
  setProgressState: (state: "idle" | "uploading" | "analyzing" | "transforming" | "verifying" | "done") => void
  setRemediateScrollTop: (scrollTop: number) => void
  addFileHistory: (name: string, content: string) => void
  resetScan: () => void
}

const getStoredHistory = (): FileHistoryEntry[] => {
  try {
    const raw = localStorage.getItem("fileHistory")
    return raw ? JSON.parse(raw) : []
  } catch {
    return []
  }
}

export const useScanStore = create<ScanState>((set, get) => ({
  originalContent: "",
  remediatedContent: "",
  analysisResults: null,
  remediationResults: null,
  verificationResults: null,
  selectedDiagnostic: null,
  jobQueueState: "idle",
  progressState: "idle",
  fileHistory: getStoredHistory(),
  remediateScrollTop: 0,

  setOriginalContent: (content) => set({ originalContent: content }),
  setRemediatedContent: (content) => set({ remediatedContent: content }),
  setAnalysisResults: (results) => set({ analysisResults: results }),
  setRemediationResults: (results) => set({ remediationResults: results }),
  setVerificationResults: (results) => set({ verificationResults: results }),
  setSelectedDiagnostic: (diagnostic) => set({ selectedDiagnostic: diagnostic }),
  
  setJobQueueState: (jobQueueState) => set({ jobQueueState }),
  setProgressState: (progressState) => set({ progressState }),
  setRemediateScrollTop: (remediateScrollTop) => set({ remediateScrollTop }),
  
  addFileHistory: (name, content) => {
    const entry: FileHistoryEntry = {
      name,
      content,
      timestamp: new Date().toLocaleTimeString(),
    }
    const current = get().fileHistory.filter((h) => h.content !== content) // deduplicate
    const updated = [entry, ...current].slice(0, 10) // keep last 10
    localStorage.setItem("fileHistory", JSON.stringify(updated))
    set({ fileHistory: updated })
  },

  resetScan: () => {
    set({
      originalContent: "",
      remediatedContent: "",
      analysisResults: null,
      remediationResults: null,
      verificationResults: null,
      selectedDiagnostic: null,
      jobQueueState: "idle",
      progressState: "idle",
      remediateScrollTop: 0,
    })
  },
}))
export default useScanStore
