import axios, { AxiosError } from "axios"
import type { AppError } from "../../types/api"

const getApiBaseUrl = () => {
  return import.meta.env.VITE_API_BASE_URL || "http://localhost:8000/api/v1"
}

export const apiClient = axios.create({
  baseURL: getApiBaseUrl(),
  headers: {
    "Content-Type": "application/json",
  },
  timeout: 10000, // 10 seconds
})

apiClient.interceptors.request.use(
  (config) => {
    config.baseURL = getApiBaseUrl()
    return config
  },
  (error) => Promise.reject(error)
)

apiClient.interceptors.response.use(
  (response) => response,
  (error: AxiosError) => {
    const appError: AppError = {
      message: "Something went wrong. Please try again.",
    }

    if (error.response) {
      const data = error.response.data as Record<string, unknown>
      appError.status = error.response.status

      let errMsg = typeof data?.message === "string" ? data.message : ""
      if (!errMsg) {
        switch (error.response.status) {
          case 400:
            errMsg = "Invalid workflow file. Please check the YAML structure."
            break
          case 404:
            errMsg = "Requested resource not found."
            break
          case 413:
            errMsg = "Workflow file too large. Maximum size is 2 MB."
            break
          case 415:
            errMsg = "Unsupported file type. Only YAML workflows are supported."
            break
          case 422:
            errMsg = "Invalid input. Please check the workflow file."
            break
          case 429:
            errMsg = "Too many requests. Please wait a moment."
            break
          case 500:
            errMsg = "Unable to process workflow. Please try again."
            break
          default:
            errMsg = "Something went wrong. Please try again."
        }
      }
      appError.message = errMsg
      appError.details = data
    } else if (axios.isCancel(error)) {
      appError.message = "Request cancelled."
    } else if (error.code === "ECONNABORTED") {
      appError.message = "Request timed out. Please try again."
    } else if (error.request) {
      appError.message = "Analysis could not be completed. Please try again."
    }

    return Promise.reject(appError)
  }
)
