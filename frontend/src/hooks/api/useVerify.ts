import { useMutation } from "@tanstack/react-query"
import { getCompilerService } from "../../services/compiler/adapter"

export interface VerifyRequest {
  originalYaml: string
  remediatedYaml: string
  signal?: AbortSignal
}

export const useVerifyMutation = () => {
  return useMutation({
    mutationFn: (payload: VerifyRequest) =>
      getCompilerService().verify(payload.originalYaml, payload.remediatedYaml, payload.signal),
  })
}
