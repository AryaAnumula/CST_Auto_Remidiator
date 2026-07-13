import React from "react"
import type { DiagnosticEntry } from "../../types/api/analysis"

let cachedOriginalContent = ""
let cachedLineOffsets: number[] = []

function getLineOffsets(originalContent: string): number[] {
  if (originalContent === cachedOriginalContent) {
    return cachedLineOffsets
  }
  const lines = originalContent.split(/\r?\n/)
  const offsets: number[] = []
  let current = 0
  for (let i = 0; i < lines.length; i++) {
    offsets.push(current)
    const hasCRLF = originalContent.indexOf("\r\n", current) === current + lines[i].length
    current += lines[i].length + (hasCRLF ? 2 : 1)
  }
  cachedOriginalContent = originalContent
  cachedLineOffsets = offsets
  return offsets
}

/**
 * Renders an original line of code, highlighting unsafe tokens strictly by mapping
 * backend offset coordinates [startOffset, endOffset] to this line.
 * Regex pattern matching is strictly prohibited here.
 */
export function highlightOriginalLine(
  text: string,
  lineNum: number,
  diagnostics: DiagnosticEntry[],
  originalContent: string,
  query: string
): React.ReactNode {
  if (!text) return text

  const L = text.length
  const styles: ("none" | "gha" | "search")[] = new Array(L).fill("none")

  // 1. Map absolute backend offsets to this line
  const lineOffsets = getLineOffsets(originalContent)
  if (lineNum > 0 && lineNum <= lineOffsets.length) {
    const startOfLine = lineOffsets[lineNum - 1]
    const endOfLine = startOfLine + L

    diagnostics.forEach((d) => {
      const sOff = d.startOffset !== undefined ? d.startOffset : d.start_offset
      const eOff = d.endOffset !== undefined ? d.endOffset : d.end_offset
      if (sOff === undefined || eOff === undefined) return

      const overlapStart = Math.max(startOfLine, sOff)
      const overlapEnd = Math.min(endOfLine, eOff)

      if (overlapStart < overlapEnd) {
        const relStart = overlapStart - startOfLine
        const relEnd = overlapEnd - startOfLine
        for (let i = relStart; i < relEnd; i++) {
          if (i >= 0 && i < L) {
            styles[i] = "gha"
          }
        }
      }
    })
  }

  // 2. Map search query matches (permitted to use string search/regex)
  if (query) {
    let idx = text.toLowerCase().indexOf(query.toLowerCase())
    const qLen = query.length
    while (idx !== -1) {
      for (let i = idx; i < idx + qLen; i++) {
        if (i >= 0 && i < L) {
          styles[i] = "search"
        }
      }
      idx = text.toLowerCase().indexOf(query.toLowerCase(), idx + qLen)
    }
  }

  // 3. Chunk and render JSX
  const segments: { text: string; style: "none" | "gha" | "search" }[] = []
  let currentStyle = styles[0]
  let currentText = ""

  for (let i = 0; i < L; i++) {
    if (styles[i] === currentStyle) {
      currentText += text[i]
    } else {
      segments.push({ text: currentText, style: currentStyle })
      currentStyle = styles[i]
      currentText = text[i]
    }
  }
  if (currentText) {
    segments.push({ text: currentText, style: currentStyle })
  }

  return (
    <>
      {segments.map((seg, idx) => {
        if (seg.style === "gha") {
          return (
            <span
              key={idx}
              className="text-red-400 font-extrabold bg-red-500/25 px-1 rounded inline-block font-mono leading-none py-0.5 border border-red-500/30"
              title="Unsafe Expression"
            >
              {seg.text}
            </span>
          )
        }
        if (seg.style === "search") {
          return (
            <mark
              key={idx}
              className="bg-amber-500/40 text-amber-100 font-bold px-0.5 rounded font-mono"
            >
              {seg.text}
            </mark>
          )
        }
        return <React.Fragment key={idx}>{seg.text}</React.Fragment>
      })}
    </>
  )
}

/**
 * Renders a remediated line of code, highlighting only added environment variable
 * bindings and reference tokens using exact string mapping of variables added by the backend.
 * Regex pattern matching is strictly prohibited here.
 */
export function highlightRemediatedLine(
  text: string,
  isAddition: boolean,
  diagnostics: DiagnosticEntry[],
  query: string
): React.ReactNode {
  if (!text) return text

  const L = text.length
  const styles: ("none" | "env" | "search")[] = new Array(L).fill("none")

  // 1. Gather env variables added by backend planned mutations
  const envVars = new Set(
    diagnostics.map((d) => d.env_var_added).filter(Boolean) as string[]
  )

  if (isAddition && envVars.size > 0) {
    envVars.forEach((v) => {
      let idx = text.indexOf(v)
      while (idx !== -1) {
        const before = idx > 0 ? text[idx - 1] : ""
        const after = idx + v.length < L ? text[idx + v.length] : ""
        
        const isWordChar = /^[a-zA-Z0-9_]$/
        const isPrefixed = before === "$"
        const hasWordBoundaryBefore = isPrefixed || before === "" || !isWordChar.test(before)
        const hasWordBoundaryAfter = after === "" || !isWordChar.test(after)

        if (hasWordBoundaryBefore && hasWordBoundaryAfter) {
          const start = isPrefixed ? idx - 1 : idx
          const end = idx + v.length
          for (let i = start; i < end; i++) {
            if (i >= 0 && i < L) {
              styles[i] = "env"
            }
          }
        }
        idx = text.indexOf(v, idx + v.length)
      }
    })
  }

  // 2. Map search query matches (permitted to use string search/regex)
  if (query) {
    let idx = text.toLowerCase().indexOf(query.toLowerCase())
    const qLen = query.length
    while (idx !== -1) {
      for (let i = idx; i < idx + qLen; i++) {
        if (i >= 0 && i < L) {
          styles[i] = "search"
        }
      }
      idx = text.toLowerCase().indexOf(query.toLowerCase(), idx + qLen)
    }
  }

  // 3. Chunk and render JSX
  const segments: { text: string; style: "none" | "env" | "search" }[] = []
  let currentStyle = styles[0]
  let currentText = ""

  for (let i = 0; i < L; i++) {
    if (styles[i] === currentStyle) {
      currentText += text[i]
    } else {
      segments.push({ text: currentText, style: currentStyle })
      currentStyle = styles[i]
      currentText = text[i]
    }
  }
  if (currentText) {
    segments.push({ text: currentText, style: currentStyle })
  }

  return (
    <>
      {segments.map((seg, idx) => {
        if (seg.style === "env") {
          return (
            <span
              key={idx}
              className="text-emerald-400 font-extrabold bg-emerald-500/25 px-1 rounded inline-block font-mono leading-none py-0.5 border border-emerald-500/30"
              title="Remediated Variable"
            >
              {seg.text}
            </span>
          )
        }
        if (seg.style === "search") {
          return (
            <mark
              key={idx}
              className="bg-amber-500/40 text-amber-100 font-bold px-0.5 rounded font-mono"
            >
              {seg.text}
            </mark>
          )
        }
        return <React.Fragment key={idx}>{seg.text}</React.Fragment>
      })}
    </>
  )
}
