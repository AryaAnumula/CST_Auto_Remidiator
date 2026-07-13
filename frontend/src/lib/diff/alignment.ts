import type { DiffLine, DiffRow, ContextMode } from "./model"

/**
 * High-performance LCS diff alignment with prefix/suffix pruning
 * and stable alignment heuristics that group deletions and additions together
 * to preserve the longest contiguous unchanged blocks.
 */
export function alignDiffLines(
  orig: readonly string[],
  rem: readonly string[]
): { left: readonly DiffLine[]; right: readonly DiffLine[] } {
  const left: DiffLine[] = []
  const right: DiffLine[] = []

  let start = 0
  let endOrig = orig.length - 1
  let endRem = rem.length - 1

  // 1. Skip matching prefix
  while (start <= endOrig && start <= endRem && orig[start] === rem[start]) {
    left.push({ type: "normal", value: orig[start], lineNum: start + 1 })
    right.push({ type: "normal", value: rem[start], lineNum: start + 1 })
    start++
  }

  // 2. Skip matching suffix
  const suffixLeft: DiffLine[] = []
  const suffixRight: DiffLine[] = []
  while (endOrig >= start && endRem >= start && orig[endOrig] === rem[endRem]) {
    suffixLeft.push({ type: "normal", value: orig[endOrig], lineNum: endOrig + 1 })
    suffixRight.push({ type: "normal", value: rem[endRem], lineNum: endRem + 1 })
    endOrig--
    endRem--
  }
  suffixLeft.reverse()
  suffixRight.reverse()

  // 3. Compute LCS on the mismatched middle part
  const n = endOrig - start + 1
  const m = endRem - start + 1

  if (n > 0 || m > 0) {
    const dp: number[][] = Array.from({ length: n + 1 }, () => new Array(m + 1).fill(0))

    for (let i = 1; i <= n; i++) {
      for (let j = 1; j <= m; j++) {
        if (orig[start + i - 1] === rem[start + j - 1]) {
          dp[i][j] = dp[i - 1][j - 1] + 1
        } else {
          dp[i][j] = Math.max(dp[i - 1][j], dp[i][j - 1])
        }
      }
    }

    let i = n
    let j = m
    const midLeft: DiffLine[] = []
    const midRight: DiffLine[] = []

    // Backtrack preferring additions then deletions to keep edits grouped
    while (i > 0 || j > 0) {
      if (i > 0 && j > 0 && orig[start + i - 1] === rem[start + j - 1]) {
        midLeft.push({ type: "normal", value: orig[start + i - 1], lineNum: start + i })
        midRight.push({ type: "normal", value: rem[start + j - 1], lineNum: start + j })
        i--
        j--
      } else if (j > 0 && (i === 0 || dp[i][j - 1] >= dp[i - 1][j])) {
        midLeft.push({ type: "spacer", value: "" })
        midRight.push({ type: "addition", value: rem[start + j - 1], lineNum: start + j })
        j--
      } else {
        midLeft.push({ type: "deletion", value: orig[start + i - 1], lineNum: start + i })
        midRight.push({ type: "spacer", value: "" })
        i--
      }
    }

    midLeft.reverse()
    midRight.reverse()

    left.push(...midLeft)
    right.push(...midRight)
  }

  left.push(...suffixLeft)
  right.push(...suffixRight)

  return { left, right }
}

/**
 * Filter aligned rows by showing only a specific number of context lines around changes.
 * Integrates stable IDs and folds identical contiguous lines.
 */
export function filterContextLines(
  left: readonly DiffLine[],
  right: readonly DiffLine[],
  contextMode: ContextMode
): readonly DiffRow[] {
  const n = left.length

  const getStableId = (l: DiffLine, r: DiffLine, idx: number): string => {
    if (l.type === "spacer") return `spacer-L-${r.lineNum}-${idx}`
    if (r.type === "spacer") return `spacer-R-${l.lineNum}-${idx}`
    return `line-${l.lineNum}-${r.lineNum}-${idx}`
  }

  if (contextMode === "all") {
    return left.map((l, idx) => ({
      id: getStableId(l, right[idx], idx),
      originalIndex: idx,
      left: l,
      right: right[idx],
    }))
  }

  const keep = new Set<number>()

  // Mark all change rows and neighbors within context range
  left.forEach((line, idx) => {
    const isChange = line.type === "deletion" || right[idx]?.type === "addition"
    if (isChange) {
      keep.add(idx)
      for (let d = 1; d <= contextMode; d++) {
        if (idx - d >= 0) keep.add(idx - d)
        if (idx + d < n) keep.add(idx + d)
      }
    }
  })

  // Build final rows with collapsed placeholders
  const rows: DiffRow[] = []
  let i = 0
  while (i < n) {
    if (keep.has(i)) {
      const l = left[i]
      const r = right[i]
      rows.push({
        id: getStableId(l, r, i),
        originalIndex: i,
        left: l,
        right: r,
      })
      i++
    } else {
      const start = i
      while (i < n && !keep.has(i)) {
        i++
      }
      const count = i - start
      rows.push({
        id: `collapsed-placeholder-${start}-${i}`,
        originalIndex: start,
        left: { type: "spacer", value: "" },
        right: { type: "spacer", value: "" },
        isCollapsedPlaceholder: true,
        collapsedCount: count,
      })
    }
  }

  return rows
}
