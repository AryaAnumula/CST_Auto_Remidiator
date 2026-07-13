import React from "react"
import { Skeleton } from "./Skeleton"

export const LoadingPipeline: React.FC = () => {
  return (
    <div className="space-y-6 bg-card border border-border rounded-xl p-6 shadow-sm">
      <div className="flex items-center justify-between border-b border-border pb-4">
        <Skeleton className="h-5 w-1/4" />
        <Skeleton className="h-4 w-12" />
      </div>
      <div className="space-y-4">
        {[1, 2, 3, 4].map((idx) => (
          <div key={idx} className="flex items-start space-x-4">
            <Skeleton className="h-6 w-6 rounded-full mt-0.5 shrink-0" />
            <div className="flex-1 space-y-2">
              <Skeleton className="h-4 w-1/3" />
              <Skeleton className="h-3 w-3/4" />
            </div>
            <Skeleton className="h-4 w-16 shrink-0" />
          </div>
        ))}
      </div>
    </div>
  )
}
