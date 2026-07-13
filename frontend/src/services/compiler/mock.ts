import type { AnalysisApiResponse, DiagnosticEntry } from "../../types/api/analysis"
import { StageStatus } from "../../types/api/pipeline"
import type { PipelineApiResponse } from "../../types/api/pipeline"
import type { VerifyApiResponse } from "../../types/api/verify"
import type { RemediateResponse } from "../api/remediate"
import type { CompilerService } from "./adapter"
import { classifyExpression } from "./mockCompilerClassification"
import verifyMock from "../../mocks/verify.json"

interface ScannedExpr {
  expression: string
  inner: string
  start: number
  end: number
}

/**
 * Balanced-brace scanner to identify ${{ ... }} expression boundaries.
 * Correctly handles single/double quoted string literals and backslash escapes.
 */
function scanExpressions(text: string): ScannedExpr[] {
  const results: ScannedExpr[] = []
  let i = 0
  while (i < text.length) {
    if (text.startsWith("${{", i)) {
      const start = i
      i += 3
      let depth = 1
      let inString: string | null = null
      let escaped = false
      
      while (i < text.length) {
        const char = text[i]
        if (escaped) {
          escaped = false
          i++
          continue
        }
        if (char === "\\") {
          escaped = true
          i++
          continue
        }
        if (inString) {
          if (char === inString) {
            inString = null
          }
          i++
          continue
        }
        if (char === "'" || char === '"') {
          inString = char
          i++
          continue
        }
        
        if (text.startsWith("}}", i) && depth === 1) {
          depth = 0
          i += 2
          break
        }
        
        if (char === "{") {
          depth++
        } else if (char === "}") {
          depth--
        }
        i++
      }
      
      if (depth === 0) {
        const end = i
        const expression = text.slice(start, end)
        const inner = text.slice(start + 3, end - 2)
        results.push({ expression, inner, start, end })
      }
    } else {
      i++
    }
  }
  return results
}

interface CompilerDecision {
  syntaxState: "VALID" | "INVALID"
  analysisState: "SAFE" | "REMEDIATE" | "BAILOUT"
  transformationState: "NONE" | "MUTATIONS_PLANNED" | "SKIPPED"
  verificationState: "NOT_RUN" | "VERIFIED" | "CERTIFIED"
  reason: string | null
}

export const mockCompilerService: CompilerService = {
  analyze: async (fileContent: string, fileName: string): Promise<AnalysisApiResponse> => {
    await new Promise((resolve) => setTimeout(resolve, 300))
    const content = fileContent.trim()

    // Line offsets calculation for absolute character positioning
    const lines = fileContent.split(/\r?\n/)
    const lineOffsets: number[] = []
    let currentPos = 0
    for (let i = 0; i < lines.length; i++) {
      lineOffsets.push(currentPos)
      currentPos += lines[i].length
      if (fileContent.substring(currentPos, currentPos + 2) === "\r\n") {
        currentPos += 2
      } else if (fileContent.substring(currentPos, currentPos + 1) === "\n") {
        currentPos += 1
      }
    }

    // 1. Detect Syntax Errors (e.g. unclosed structures)
    const hasSyntaxError =
      content.startsWith("name: [unclosed") ||
      content.includes("INVALID_YAML_SYNTAX") ||
      (content.match(/\$\{\{/g) || []).length !== (content.match(/\}\}/g) || []).length

    if (hasSyntaxError) {
      return {
        file: fileName,
        decision: "BAILOUT",
        diagnostics: [],
        metrics: {
          expression_count: 0,
          trusted_count: 0,
          untrusted_count: 0,
          bailout_count: 0,
          expressionCount: 0,
          trustedCount: 0,
          untrustedCount: 0,
          bailoutCount: 0,
        },
      }
    }

    // 2. Scan YAML structures (Jobs -> Steps -> Run Commands -> Expressions)
    let jobId = "default"
    let activeStepName = ""
    let inJobs = false
    let stepIdx = 0

    interface MockStep {
      name: string
      run: string
      scalarType: "plain" | "block"
      jobId: string
      stepIdx: number
      lineIndex: number // 0-indexed line in file
      indentStr: string
      blockLines?: { text: string; lineIndex: number }[]
    }

    const steps: MockStep[] = []

    for (let i = 0; i < lines.length; i++) {
      const line = lines[i]
      const trimmed = line.trim()

      if (trimmed.startsWith("jobs:")) {
        inJobs = true
        continue
      }

      if (inJobs) {
        const jobMatch = line.match(/^  ([a-zA-Z0-9_-]+):/)
        if (jobMatch) {
          jobId = jobMatch[1]
          stepIdx = 0
          continue
        }
      }

      // Detect step block starter
      if (line.match(/^\s*-\s+/)) {
        stepIdx++
        const nameMatch = line.match(/name:\s*(.*)/)
        if (nameMatch) {
          activeStepName = nameMatch[1].replace(/['"]/g, "")
        } else {
          activeStepName = `Step ${stepIdx}`
        }
      }

      const stepNameMatch = line.match(/^\s*name:\s*(.*)/)
      if (stepNameMatch && line.startsWith("      ")) {
        activeStepName = stepNameMatch[1].replace(/['"]/g, "")
      }

      // Match run block
      const runMatch = line.match(/^(\s*)run:\s*(.*)/)
      if (runMatch) {
        const indent = runMatch[1]
        const rest = runMatch[2].trim()
        let scalarType: "plain" | "block" = "plain"
        let runValue = rest
        let blockLinesList: { text: string; lineIndex: number }[] = []

        // Verify the 6 block scalar indicator styles: |, >, |-, >-, |+, >+
        const isBlockIndicator = /^(?:[|>]|\|-|>-|\|\+|>\+)/.test(rest)
        if (isBlockIndicator) {
          scalarType = "block"
          const runIndent = indent.length
          let j = i + 1
          while (j < lines.length) {
            const nextLine = lines[j]
            const nextIndent = nextLine.match(/^\s*/)?.[0]?.length || 0
            if (nextLine.trim() !== "" && nextIndent <= runIndent) {
              break
            }
            blockLinesList.push({ text: nextLine, lineIndex: j })
            j++
          }
          runValue = blockLinesList.map(bl => bl.text).join("\n")
          i = j - 1 // Skip block lines in outer loop
        }

        steps.push({
          name: activeStepName || `Step ${stepIdx}`,
          run: runValue,
          scalarType,
          jobId,
          stepIdx,
          lineIndex: runMatch[2].trim() ? i : i + 1,
          indentStr: indent,
          blockLines: blockLinesList,
        })
      }
    }

    const diagnostics: DiagnosticEntry[] = []

    steps.forEach((step) => {
      const scanned = scanExpressions(step.run)

      scanned.forEach((e) => {
        const classification = classifyExpression(e.inner)

        // Map absolute character coordinates
        let lineNum = step.lineIndex + 1
        let colNum = 1
        let absoluteStart = 0
        let absoluteEnd = 0

        if (step.scalarType === "plain") {
          const runLineText = lines[step.lineIndex]
          const runKeyIdx = runLineText.indexOf("run:")
          const runValueIdx = runLineText.indexOf(step.run, runKeyIdx + 4)
          const runTextOffset = runValueIdx !== -1 ? runValueIdx : runKeyIdx + 4

          colNum = runTextOffset + e.start + 1
          absoluteStart = lineOffsets[step.lineIndex] + (colNum - 1)
          absoluteEnd = absoluteStart + e.expression.length
        } else if (step.blockLines && step.blockLines.length > 0) {
          let accum = 0
          let found = false
          for (let k = 0; k < step.blockLines.length; k++) {
            const bl = step.blockLines[k]
            const nextAccum = accum + bl.text.length + 1 // +1 for newline character
            if (e.start >= accum && e.start < accum + bl.text.length) {
              const colOffset = e.start - accum
              lineNum = bl.lineIndex + 1
              colNum = colOffset + 1
              absoluteStart = lineOffsets[bl.lineIndex] + colOffset
              absoluteEnd = absoluteStart + e.expression.length
              found = true
              break
            }
            accum = nextAccum
          }

          if (!found) {
            // Fallback to first line of block scalar
            lineNum = step.lineIndex + 1
            colNum = 1
            absoluteStart = lineOffsets[step.lineIndex]
            absoluteEnd = absoluteStart + e.expression.length
          }
        }

        // Determine reason and action outcomes
        let action: "PATCHED" | "SKIPPED" | "NONE" = "NONE"
        let reason: string | null = null
        let env_var_added: string | null = null

        // Check unsupported runner/shell simulation options from mock file comments
        const isUnsupportedRunner = step.run.includes("UNSUPPORTED_RUNNER")
        const isUnsupportedShell = step.run.includes("UNSUPPORTED_SHELL")

        if (isUnsupportedRunner) {
          action = "SKIPPED"
          reason = "UNSUPPORTED_RUNNER"
        } else if (isUnsupportedShell) {
          action = "SKIPPED"
          reason = "UNSUPPORTED_SHELL"
        } else if (classification === "UNTRUSTED") {
          if (step.scalarType === "block") {
            action = "SKIPPED"
            reason = "BLOCK_SCALAR_OUT_OF_SCOPE"
          } else {
            action = "PATCHED"
            reason = "PATCHED"
            let nameKey = e.inner
              .replace("github.event.", "")
              .replace("github.", "")
              .replace(/\./g, "_")
              .replace(/\[\s*['"]/g, "_")
              .replace(/['"]\s*\]/g, "")
              .toUpperCase()
              .trim()

            if (!nameKey) nameKey = "UNTRUSTED_VAR"
            env_var_added = nameKey
          }
        } else {
          action = "SKIPPED"
          reason = classification === "TRUSTED" ? "TRUSTED" : "AMBIGUOUS"
        }

        diagnostics.push({
          file: fileName,
          job_id: step.jobId,
          step: step.stepIdx,
          step_id: null,
          action,
          reason,
          env_var_added,
          expression_text: e.expression,
          classification,
          scalar_type: step.scalarType,
          start_offset: absoluteStart,
          end_offset: absoluteEnd,
          startOffset: absoluteStart,
          endOffset: absoluteEnd,
          line: lineNum,
          column: colNum,
          expressionLength: e.expression.length,
          stepIndex: step.stepIdx,
          jobId: step.jobId,
        })
      })
    })

    let decision: "SAFE" | "REMEDIATE" | "BAILOUT" = "SAFE"
    const hasUntrusted = diagnostics.some((d) => d.classification === "UNTRUSTED")
    const hasBlockBailout = diagnostics.some((d) => d.reason === "BLOCK_SCALAR_OUT_OF_SCOPE")
    const hasUnsupportedRunner = diagnostics.some((d) => d.reason === "UNSUPPORTED_RUNNER")
    const hasUnsupportedShell = diagnostics.some((d) => d.reason === "UNSUPPORTED_SHELL")

    if (hasBlockBailout || hasUnsupportedRunner || hasUnsupportedShell) {
      decision = "BAILOUT"
    } else if (hasUntrusted) {
      decision = "REMEDIATE"
    }

    return {
      file: fileName,
      decision,
      diagnostics,
      metrics: {
        expression_count: diagnostics.length,
        trusted_count: diagnostics.filter((d) => d.classification === "TRUSTED").length,
        untrusted_count: diagnostics.filter((d) => d.classification === "UNTRUSTED").length,
        bailout_count: diagnostics.filter((d) => d.classification === "AMBIGUOUS").length,
        expressionCount: diagnostics.length,
        trustedCount: diagnostics.filter((d) => d.classification === "TRUSTED").length,
        untrustedCount: diagnostics.filter((d) => d.classification === "UNTRUSTED").length,
        bailoutCount: diagnostics.filter((d) => d.classification === "AMBIGUOUS").length,
      },
    }
  },

  pipeline: async (fileContent: string, fileName: string): Promise<PipelineApiResponse> => {
    await new Promise((resolve) => setTimeout(resolve, 300))
    const content = fileContent.trim()

    // 1. Check for Syntax Errors
    const hasSyntaxError =
      content.startsWith("name: [unclosed") ||
      content.includes("INVALID_YAML_SYNTAX") ||
      (content.match(/\$\{\{/g) || []).length !== (content.match(/\}\}/g) || []).length

    // 2. Fetch diagnostics to build the compiler decision
    const analyzeResult = await mockCompilerService.analyze(fileContent, fileName)
    const diagnostics = analyzeResult.diagnostics

    let decision: CompilerDecision = {
      syntaxState: "VALID",
      analysisState: "SAFE",
      transformationState: "NONE",
      verificationState: "NOT_RUN",
      reason: null,
    }

    if (hasSyntaxError) {
      decision.syntaxState = "INVALID"
      decision.analysisState = "BAILOUT"
      decision.reason = "SYNTAX_ERROR"
    } else {
      const hasUntrusted = diagnostics.some((d) => d.classification === "UNTRUSTED")
      const hasBlockBailout = diagnostics.some((d) => d.reason === "BLOCK_SCALAR_OUT_OF_SCOPE")
      const hasUnsupportedRunner = diagnostics.some((d) => d.reason === "UNSUPPORTED_RUNNER")
      const hasUnsupportedShell = diagnostics.some((d) => d.reason === "UNSUPPORTED_SHELL")

      if (hasBlockBailout) {
        decision.analysisState = "BAILOUT"
        decision.transformationState = "SKIPPED"
        decision.verificationState = "VERIFIED"
        decision.reason = "BLOCK_SCALAR_OUT_OF_SCOPE"
      } else if (hasUnsupportedRunner) {
        decision.analysisState = "BAILOUT"
        decision.transformationState = "SKIPPED"
        decision.verificationState = "VERIFIED"
        decision.reason = "UNSUPPORTED_RUNNER"
      } else if (hasUnsupportedShell) {
        decision.analysisState = "BAILOUT"
        decision.transformationState = "SKIPPED"
        decision.verificationState = "VERIFIED"
        decision.reason = "UNSUPPORTED_SHELL"
      } else if (hasUntrusted) {
        decision.analysisState = "REMEDIATE"
        decision.transformationState = "MUTATIONS_PLANNED"
        decision.verificationState = "CERTIFIED"
        decision.reason = "VULNERABILITIES_DETECTED"
      } else {
        decision.analysisState = "SAFE"
        decision.transformationState = "NONE"
        decision.verificationState = "VERIFIED"
        decision.reason = diagnostics.length > 0 ? "NO_PATCH_REQUIRED" : "NO_EXPRESSIONS_FOUND"
      }
    }

    // Define 100% derived stages based on the CompilerDecision
    const stages: PipelineApiResponse["stages"] = []

    // Stage 1: Ingest & Parse
    const stage1Failed = decision.syntaxState === "INVALID"
    stages.push({
      stage: 1,
      name: "Ingest & Parse",
      status: stage1Failed ? StageStatus.FAILED : StageStatus.COMPLETED,
      duration_ms: stage1Failed ? 12 : 15,
      reason: stage1Failed ? "YAML_PARSE_ERROR" : null,
      logs: stage1Failed
        ? ["Ingestion error: Mismatched or unclosed structures detected.", "Aborting compilation flow."]
        : ["Ingestion successful.", "Parsed YAML document."],
    })

    // Stages 2 to 4
    const subsequentStatus = stage1Failed ? StageStatus.BLOCKED : StageStatus.COMPLETED
    stages.push({
      stage: 2,
      name: "Concrete Syntax Tree",
      status: subsequentStatus,
      duration_ms: stage1Failed ? 0 : 20,
      reason: stage1Failed ? "PARENT_STAGE_FAILED" : null,
      logs: stage1Failed ? [] : ["Lossless CST constructed successfully."],
    })

    stages.push({
      stage: 3,
      name: "Semantic Reconstruction",
      status: subsequentStatus,
      duration_ms: stage1Failed ? 0 : 35,
      reason: stage1Failed ? "PARENT_STAGE_FAILED" : null,
      logs: stage1Failed ? [] : [`Walked GHA steps. Identified ${diagnostics.length} expression sites.`],
    })

    stages.push({
      stage: 4,
      name: "Metadata Resolution",
      status: subsequentStatus,
      duration_ms: stage1Failed ? 0 : 12,
      reason: stage1Failed ? "PARENT_STAGE_FAILED" : null,
      logs: stage1Failed ? [] : ["Position tracking offsets mapped.", "Step environment bindings resolved."],
    })

    // Stage 5: Security Analysis
    let stage5Reason = decision.reason
    stages.push({
      stage: 5,
      name: "Security Analysis",
      status: subsequentStatus,
      duration_ms: stage1Failed ? 0 : 18,
      reason: stage1Failed ? "PARENT_STAGE_FAILED" : stage5Reason,
      logs: stage1Failed
        ? []
        : stage5Reason === "BLOCK_SCALAR_OUT_OF_SCOPE"
        ? [
            "Vulnerability checks executed.",
            "Bailout warning: Block scalar formatting found with untrusted content.",
            "Safety check status: BAILED.",
          ]
        : stage5Reason === "UNSUPPORTED_RUNNER"
        ? [
            "Vulnerability checks executed.",
            "Bailout warning: Unsupported runs-on runner found.",
            "Safety check status: BAILED.",
          ]
        : stage5Reason === "UNSUPPORTED_SHELL"
        ? [
            "Vulnerability checks executed.",
            "Bailout warning: Unsupported shell configuration detected.",
            "Safety check status: BAILED.",
          ]
        : stage5Reason === "VULNERABILITIES_DETECTED"
        ? [
            "Vulnerability checks executed.",
            `Found ${diagnostics.filter((d) => d.classification === "UNTRUSTED").length} command injection risks.`,
            "Safety check status: REMEDIATE.",
          ]
        : [
            "Security verification cleared.",
            `Found ${diagnostics.length} trusted/ambiguous expression sites.`,
            "Safety check status: SAFE.",
          ],
    })

    // Stage 6: Copy-on-Write Transformation
    const isTransformed = decision.transformationState === "MUTATIONS_PLANNED"
    const stage6Status = stage1Failed
      ? StageStatus.BLOCKED
      : isTransformed
      ? StageStatus.COMPLETED
      : StageStatus.SKIPPED

    stages.push({
      stage: 6,
      name: "Copy-on-Write Transformation",
      status: stage6Status,
      duration_ms: stage6Status === StageStatus.COMPLETED ? 28 : 0,
      reason: stage1Failed ? "PARENT_STAGE_FAILED" : stage5Reason,
      logs: stage1Failed
        ? []
        : stage6Status === StageStatus.SKIPPED
        ? [`Skipping mutations stage. Reason: ${stage5Reason}`]
        : [
            `Planned ${diagnostics.filter((d) => d.action === "PATCHED").length} step-level environment maps.`,
            "Copy-on-write nodes mutated.",
          ],
    })

    // Stage 7: Serializer
    const stage7Status = stage6Status
    stages.push({
      stage: 7,
      name: "Serializer",
      status: stage7Status,
      duration_ms: stage7Status === StageStatus.COMPLETED ? 22 : 0,
      reason: stage1Failed ? "PARENT_STAGE_FAILED" : stage5Reason,
      logs: stage1Failed
        ? []
        : stage7Status === StageStatus.SKIPPED
        ? ["Skipping serialization. Original file preserved."]
        : ["Serialized mutated CST map back to text."],
    })

    // Stage 8: Verification & Certification
    const stage8Status = stage1Failed ? StageStatus.BLOCKED : StageStatus.COMPLETED
    const stage8Reason = decision.verificationState === "CERTIFIED" ? "CERTIFIED" : "VERIFIED"
    stages.push({
      stage: 8,
      name: "Verification & Certification",
      status: stage8Status,
      duration_ms: stage1Failed ? 0 : 15,
      reason: stage1Failed ? "PARENT_STAGE_FAILED" : stage8Reason,
      logs: stage1Failed
        ? []
        : [
            "Pass 1/5: SyntaxPass -> PASS",
            "Pass 2/5: SemanticPass -> PASS",
            "Pass 3/5: FormatPass -> PASS" + (stage7Status === StageStatus.SKIPPED ? " (Original preserved)" : ""),
            "Pass 4/5: SecurityPass -> PASS",
            "Pass 5/5: InvariantPass -> PASS",
            stage8Reason === "CERTIFIED" ? "Workflow certified and remediated." : "Workflow certified successfully.",
          ],
    })

    return {
      success: !stage1Failed,
      stages,
      decision,
      metrics: {
        linesParsed: fileContent.split("\n").length,
        stepsFound: 2,
        expressionsFound: 2,
        untrustedFound: 1,
        mutationsPlanned: 1,
        compilationTimeMs: 120.0,
        verificationTimeMs: 40.0,
      },
    }
  },

  verify: async (_originalYaml: string, _remediatedYaml: string): Promise<VerifyApiResponse> => {
    await new Promise((resolve) => setTimeout(resolve, 300))
    return verifyMock as any
  },

  remediate: async (fileContent: string, _fileName: string): Promise<RemediateResponse> => {
    await new Promise((resolve) => setTimeout(resolve, 300))
    const lines = fileContent.split(/\r?\n/)
    const resultLines: string[] = []
    
    let i = 0
    while (i < lines.length) {
      const line = lines[i]
      const runMatch = line.match(/^(\s*)run:\s*(.*)/)
      if (runMatch) {
        const indent = runMatch[1]
        const rest = runMatch[2].trim()
        
        const isBlockScalar = /^(?:[|>]|\|-|>-|\|\+|>\+)/.test(rest)
        if (isBlockScalar) {
          resultLines.push(line)
          i++
          continue
        }
        
        const scanned = scanExpressions(line)
        const untrustedExprs = scanned.filter(e => classifyExpression(e.inner) === "UNTRUSTED")
        
        if (untrustedExprs.length > 0) {
          resultLines.push(`${indent}env:`)
          const generatedVars: { varName: string; originalExpr: string }[] = []
          
          untrustedExprs.forEach(e => {
            let varName = e.inner
              .replace("github.event.", "")
              .replace("github.", "")
              .replace(/\./g, "_")
              .replace(/\[\s*['"]/g, "_")
              .replace(/['"]\s*\]/g, "")
              .toUpperCase()
              .trim()
            
            if (!varName) varName = "UNTRUSTED_VAR"
            generatedVars.push({ varName, originalExpr: e.expression })
            resultLines.push(`${indent}  ${varName}: ${e.expression}`)
          })
          
          let remediatedLine = line
          generatedVars.forEach(v => {
            remediatedLine = remediatedLine
              .replace(`"${v.originalExpr}"`, `"$${v.varName}"`)
              .replace(`'${v.originalExpr}'`, `'$${v.varName}'`)
              .replace(v.originalExpr, `$${v.varName}`)
          })
          resultLines.push(remediatedLine)
        } else {
          resultLines.push(line)
        }
      } else {
        resultLines.push(line)
      }
      i++
    }
    
    const remediated_yaml = resultLines.join("\n")
    return {
      original_yaml: fileContent,
      remediated_yaml,
      report: [],
      diff_summary: "No differences.",
      mutation_summary: "Patched 0 expressions.",
      download_filename: "remediated_workflow.yml",
    }
  },
}
