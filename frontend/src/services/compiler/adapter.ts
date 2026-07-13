import type { AnalysisApiResponse } from "../../types/api/analysis"
import type { PipelineApiResponse } from "../../types/api/pipeline"
import type { VerifyApiResponse } from "../../types/api/verify"
import type { RemediateResponse } from "../api/remediate"
import { mockCompilerService } from "./mock"
import { realCompilerService } from "./real"
import { COMPILER_MODE } from "../../config/compiler"

export interface CompilerService {
  analyze(fileContent: string, fileName: string, signal?: AbortSignal): Promise<AnalysisApiResponse>
  pipeline(fileContent: string, fileName: string, signal?: AbortSignal): Promise<PipelineApiResponse>
  verify(
    originalYaml: string,
    remediatedYaml: string,
    signal?: AbortSignal
  ): Promise<VerifyApiResponse>
  remediate(fileContent: string, fileName: string, signal?: AbortSignal): Promise<RemediateResponse>
}

export const getCompilerService = (): CompilerService => {
  if (COMPILER_MODE === "mock") {
    return mockCompilerService
  }
  return realCompilerService
}
