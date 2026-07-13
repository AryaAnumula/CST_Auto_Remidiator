import React from "react"

export const Docs: React.FC = () => {
  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-3xl font-bold tracking-tight">Compiler Documentation</h1>
        <p className="text-muted-foreground text-slate-400 mt-1">
          Detailed guide on the CST Auto-Remediator core stages, threat models, and architectural decisions.
        </p>
      </div>

      <div className="grid gap-6 md:grid-cols-2">
        <div className="bg-card border border-border rounded-xl p-6 space-y-3">
          <h2 className="text-lg font-bold text-success">Threat Model Scope</h2>
          <p className="text-sm text-slate-400">
            Version 1 remediates plain scalar variables inside <code>run</code> steps. Unsupported shells, composite actions, and complex code evaluation blocks (such as <code>eval</code>) are flagged as BAILOUTs.
          </p>
        </div>
        <div className="bg-card border border-border rounded-xl p-6 space-y-3">
          <h2 className="text-lg font-bold text-success">Copy-on-Write CST</h2>
          <p className="text-sm text-slate-400">
            The rewriter constructs immutable green tree mappings and copies elements up to the root only when modifications occur, preserving indentations and inline comments.
          </p>
        </div>
      </div>
    </div>
  )
}
