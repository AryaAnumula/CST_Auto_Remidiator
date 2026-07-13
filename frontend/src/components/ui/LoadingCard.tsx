import React from "react"
import { Skeleton } from "./Skeleton"

export const LoadingCard: React.FC = () => {
  return (
    <div className="bg-card border border-border rounded-xl p-6 space-y-4 shadow-sm">
      <Skeleton className="h-4 w-1/3" />
      <Skeleton className="h-8 w-2/3" />
      <Skeleton className="h-3 w-1/2" />
    </div>
  )
}
