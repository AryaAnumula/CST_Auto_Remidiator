import { useMemo } from "react"
import type { DiffLine } from "./model"

/**
 * Hook to calculate unique, sorted navigation target indices,
 * combining backend planned mutations and user search matches.
 * Strictly operates on real source line indexes, ignoring spacer rows.
 */
export function useDiffNavigation(
  leftLines: readonly DiffLine[],
  rightLines: readonly DiffLine[],
  searchQuery: string
) {
  // Find lines where a real deletion or addition occurs
  const changeIndices = useMemo(() => {
    const indices: number[] = []
    leftLines.forEach((line, idx) => {
      const isChange = line.type === "deletion" || rightLines[idx]?.type === "addition"
      if (isChange) {
        indices.push(idx)
      }
    })
    return indices
  }, [leftLines, rightLines])

  // Find lines matching search query on real content only (ignores spacers)
  const navigationIndices = useMemo(() => {
    const indices = new Set<number>()
    
    // Add planned mutations
    changeIndices.forEach((idx) => indices.add(idx))

    // Add search matches
    if (searchQuery) {
      const q = searchQuery.toLowerCase()
      leftLines.forEach((line, idx) => {
        if (line.type !== "spacer" && line.value.toLowerCase().includes(q)) {
          indices.add(idx)
        }
      })
      rightLines.forEach((line, idx) => {
        if (line.type !== "spacer" && line.value.toLowerCase().includes(q)) {
          indices.add(idx)
        }
      })
    }

    return Array.from(indices).sort((a, b) => a - b)
  }, [changeIndices, leftLines, rightLines, searchQuery])

  return {
    changeIndices,
    navigationIndices,
  }
}
