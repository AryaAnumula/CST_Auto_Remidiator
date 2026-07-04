import { apiClient } from "../api/client"
import type { AnalysisApiResponse } from "../../types/api/analysis"
import type { PipelineApiResponse } from "../../types/api/pipeline"
import type { VerifyApiResponse } from "../../types/api/verify"
import type { RemediateResponse } from "../api/remediate"
import type { CompilerService } from "./adapter"

export const realCompilerService: CompilerService = {
  analyze: async (fileContent: string, fileName: string, signal?: AbortSignal) => {
    const response = await apiClient.post<AnalysisApiResponse>("/analyze", {
      file_content: fileContent,
      file_name: fileName,
    }, { signal })
    return response.data
  },

  pipeline: async (fileContent: string, fileName: string, signal?: AbortSignal) => {
    const response = await apiClient.post<PipelineApiResponse>("/pipeline", {
      file_content: fileContent,
      file_name: fileName,
    }, { signal })
    return response.data
  },

  verify: async (originalYaml: string, remediatedYaml: string, signal?: AbortSignal) => {
    const response = await apiClient.post<VerifyApiResponse>("/verify", {
      original_yaml: originalYaml,
      remediated_yaml: remediatedYaml,
    }, { signal })
    return response.data
  },

  remediate: async (fileContent: string, fileName: string, signal?: AbortSignal) => {
    const response = await apiClient.post<RemediateResponse>("/remediate", {
      file_content: fileContent,
      file_name: fileName,
    }, { signal })
    return response.data
  },
}
