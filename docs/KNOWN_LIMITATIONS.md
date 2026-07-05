# Version 1.0 Scope & Known Limitations

## Supported Features

- **Plain Scalar run Commands**: Single-line run commands remediated inline.
- **Single-line Expressions**: Deterministic detection, mapping, and remediation of single-line GHA expressions.
- **Environment Resolution & Reuse**: Resolves environment variable scoping and reuses existing matched variables.
- **Existing Env Detection**: Audits and reports pre-existing environment bindings containing untrusted secrets.
- **Trust Classification**: Classifies expressions dynamically as `TRUSTED`, `UNTRUSTED`, or `AMBIGUOUS`.
- **Mutation Planning & Serialization**: Generates sound edits and serializes them, preserving comments and format structure.
- **Deterministic Verification**: End-to-end Stage 1–8 compiler pipeline verification.

## Not Yet Supported

- **Block Scalar Remediation**: Multi-line YAML literal (`|`) and folded (`>`) block command remediation is currently out-of-scope (skipped/bailed out).
- **Folded Scalar Remediation**: Remediation within folded scalars is not supported.
- **Multi-line Shell Scripts**: Complex multi-line execution scripts are bypassed/bailed out.
- **Nested Shell Parsing**: Shell syntax analysis inside complex commands is out-of-scope.
- **Complex Bash Command Decomposition**: Breaking down pipelines, shell conditionals, or advanced redirects.

These features are planned for Version 2.
