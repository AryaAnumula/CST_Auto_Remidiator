import { apiClient } from "./client"

export interface RemediateRequest {
  file_content: string
}

export interface RemediateContext {
  original_yaml: string
  remediated_yaml: string
  original_cst?: any
  remediated_cst?: any
}

export interface RemediateResponse {
  original_yaml: string
  remediated_yaml: string
  report: Array<Record<string, any>>
  diff_summary: string
  mutation_summary: string
  download_filename: string
  context?: RemediateContext
}

export const remediateWorkflow = async (payload: RemediateRequest): Promise<RemediateResponse> => {
  const response = await apiClient.post<RemediateResponse>("/remediate", payload)
  return response.data
}
