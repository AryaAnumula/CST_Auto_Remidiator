// Mock Compiler Classification Dictionary
// NOTE: This file exists solely for frontend emulation during Stage 2.5 development
// and will be removed once FastAPI integration is complete.

export type TrustLevel = "TRUSTED" | "UNTRUSTED" | "AMBIGUOUS"

/**
 * Classify a GHA context variable path (e.g. "github.event.issue.title")
 */
export function classifyPath(path: string): TrustLevel {
  const norm = path.replace(/\[\s*['"]([\w-]+)['"]\s*\]/g, ".$1").toLowerCase().trim()
  
  if (norm.startsWith("github.event.") || norm.startsWith("github.event[")) {
    return "UNTRUSTED"
  }
  if (norm === "github.head_ref" || norm === "github.base_ref") {
    return "UNTRUSTED"
  }
  if (norm === "github.repository" || norm === "github.workflow" || norm === "github.sha" || norm === "github.run_id") {
    return "TRUSTED"
  }
  if (norm.startsWith("github.")) {
    return "AMBIGUOUS"
  }
  if (norm.startsWith("runner.")) {
    return "TRUSTED"
  }
  if (norm.startsWith("secrets.")) {
    return "TRUSTED"
  }
  if (norm.startsWith("vars.")) {
    return "TRUSTED"
  }
  if (norm.startsWith("inputs.")) {
    return "UNTRUSTED"
  }
  if (norm.startsWith("matrix.")) {
    return "UNTRUSTED"
  }
  if (norm.startsWith("needs.")) {
    return "AMBIGUOUS"
  }
  if (norm.startsWith("env.")) {
    // env.* is simplified to AMBIGUOUS on the frontend to avoid duplicate data-flow logic
    return "AMBIGUOUS"
  }
  
  return "AMBIGUOUS"
}

/**
 * Extract context variables from expression text
 */
export function extractPathsFromText(exprText: string): string[] {
  const pathRegex = /\b(github|secrets|vars|runner|inputs|matrix|env|needs)(?:\.[\w-]+|\[\s*['"][\w-]+['"]\s*\])+/gi
  const matches: string[] = []
  let match
  while ((match = pathRegex.exec(exprText)) !== null) {
    matches.push(match[0])
  }
  return matches
}

/**
 * Classify an entire expression string containing potentially multiple variables
 */
export function classifyExpression(exprText: string): TrustLevel {
  const paths = extractPathsFromText(exprText)
  if (paths.length === 0) {
    return "TRUSTED"
  }
  const levels = paths.map(classifyPath)
  if (levels.includes("UNTRUSTED")) {
    return "UNTRUSTED"
  }
  if (levels.includes("AMBIGUOUS")) {
    return "AMBIGUOUS"
  }
  return "TRUSTED"
}
