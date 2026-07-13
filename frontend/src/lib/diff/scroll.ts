import { useRef, useCallback } from "react"

/**
 * Hook to synchronize horizontal scrolling only.
 * Vertical scroll is handled natively by a single vertical container.
 */
export function useSyncScrolling(syncHorizontal: boolean) {
  const leftScrollRef = useRef<HTMLDivElement>(null)
  const rightScrollRef = useRef<HTMLDivElement>(null)
  const isScrollingRef = useRef<"left" | "right" | null>(null)

  const handleLeftScroll = useCallback((e: React.UIEvent<HTMLDivElement>) => {
    if (!syncHorizontal) return
    if (isScrollingRef.current === "right") return
    isScrollingRef.current = "left"

    const left = e.currentTarget
    if (rightScrollRef.current) {
      rightScrollRef.current.scrollLeft = left.scrollLeft
    }

    setTimeout(() => {
      if (isScrollingRef.current === "left") {
        isScrollingRef.current = null
      }
    }, 50)
  }, [syncHorizontal])

  const handleRightScroll = useCallback((e: React.UIEvent<HTMLDivElement>) => {
    if (!syncHorizontal) return
    if (isScrollingRef.current === "left") return
    isScrollingRef.current = "right"

    const right = e.currentTarget
    if (leftScrollRef.current) {
      leftScrollRef.current.scrollLeft = right.scrollLeft
    }

    setTimeout(() => {
      if (isScrollingRef.current === "right") {
        isScrollingRef.current = null
      }
    }, 50)
  }, [syncHorizontal])

  const resetScroll = useCallback(() => {
    if (leftScrollRef.current) {
      leftScrollRef.current.scrollLeft = 0
    }
    if (rightScrollRef.current) {
      rightScrollRef.current.scrollLeft = 0
    }
  }, [])

  return {
    leftScrollRef,
    rightScrollRef,
    handleLeftScroll,
    handleRightScroll,
    resetScroll,
  }
}
