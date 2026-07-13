import { useMutation } from "@tanstack/react-query"
import { getCompilerService } from "../../services/compiler/adapter"

export interface AnalyzeRequest {
  fileContent: string
  fileName: string
  signal?: AbortSignal
}

export const useAnalyzeMutation = () => {
  return useMutation({
    mutationFn: (payload: AnalyzeRequest) =>
      getCompilerService().analyze(payload.fileContent, payload.fileName, payload.signal),
  })
}
