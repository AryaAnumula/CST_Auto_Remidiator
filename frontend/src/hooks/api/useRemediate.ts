import { useMutation } from "@tanstack/react-query"
import { getCompilerService } from "../../services/compiler/adapter"

export interface RemediateRequest {
  fileContent: string
  fileName: string
  signal?: AbortSignal
}

export const useRemediateMutation = () => {
  return useMutation({
    mutationFn: (payload: RemediateRequest) =>
      getCompilerService().remediate(payload.fileContent, payload.fileName, payload.signal),
  })
}
export default useRemediateMutation
