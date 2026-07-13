export interface CompilerLog {
  timestamp: string
  stage: number
  level: "INFO" | "WARN" | "ERROR" | "SUCCESS"
  message: string
}
