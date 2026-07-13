export interface DiffLine {
  readonly type: "normal" | "addition" | "deletion" | "spacer"
  readonly value: string
  readonly lineNum?: number
}

export interface DiffRow {
  readonly id: string
  readonly originalIndex: number
  readonly left: DiffLine
  readonly right: DiffLine
  readonly isCollapsedPlaceholder?: boolean
  readonly collapsedCount?: number
}

export type ContextMode = "all" | 3 | 5 | 10
