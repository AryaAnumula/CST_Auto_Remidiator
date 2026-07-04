import { useMutation } from "@tanstack/react-query"
import { getCompilerService } from "../../services/compiler/adapter"

export interface PipelineRequest {
  fileContent: string
  fileName: string
  signal?: AbortSignal
}

export const usePipelineMutation = () => {
  return useMutation({
    mutationFn: (payload: PipelineRequest) =>
      getCompilerService().pipeline(payload.fileContent, payload.fileName, payload.signal),
  })
}
