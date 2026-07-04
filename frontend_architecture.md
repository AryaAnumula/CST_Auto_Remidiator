# CST Auto-Remediator Frontend Architecture Specification

This document details the frontend architecture, component layout, data store layouts, routing configurations, and API integrations for the **CST Auto-Remediator Dashboard** application.

---

## 1. Architectural Principles

The frontend client is governed by three core architectural rules:
1. **Strict Compiler-Backend Decoupling**: The frontend contains zero compiler logic. It is a presentation and interaction layer that communicates with the FastAPI backend through structured HTTP endpoints.
2. **Modular Components**: Components are isolated and self-contained, allowing them to be replaced or modified without affecting surrounding layouts. Many React component primitives are designed to be compatible with Google Stitch.
3. **Robust Safety & Usability**: Includes defensive rendering paths, centralized error boundaries, and visual loaders (skeletons and timelines) to provide a smooth user experience.

---

## 2. Directory Structure

The frontend application uses a modular structure inside the `frontend/` directory:

```
frontend/
├── public/                       # Static public assets
├── src/
│   ├── assets/                   # Fonts, icons, and static graphics
│   ├── components/               # Google Stitch-friendly reusable components
│   │   ├── ui/                   # Atomic shadcn/ui components
│   │   │   ├── Button.tsx
│   │   │   ├── Card.tsx
│   │   │   ├── Table.tsx
│   │   │   ├── Input.tsx
│   │   │   ├── Skeleton.tsx       # Loading placeholders
│   │   │   ├── LoadingCard.tsx
│   │   │   └── LoadingPipeline.tsx
│   │   ├── layout/               # Global shell layouts
│   │   │   ├── Layout.tsx        # Shell wrapping Sidebar and Navbar
│   │   │   ├── Sidebar.tsx       # Navigation using compiler terminology
│   │   │   └── Navbar.tsx        # Top status and theme toggles
│   │   ├── compiler/             # Stage visualization components
│   │   │   ├── PipelineTimeline.tsx # Vertical step pipeline progress
│   │   │   ├── CompilerStageCard.tsx # Detailed card for individual stages
│   │   │   ├── ExecutionLog.tsx      # Terminal-style output log
│   │   │   └── PipelineGraph.tsx     # Visual step execution graph
│   │   ├── diff/                 # PR-style code comparison components
│   │   │   └── CodeDiff.tsx      # Side-by-side original/mutated viewer
│   │   ├── verification/         # Stage 8 verification components
│   │   │   └── VerificationChecks.tsx # Validation pass list with metrics
│   │   └── ErrorBoundary.tsx     # App crash boundary handler
│   ├── pages/                    # Main route container components
│   │   ├── Dashboard.tsx         # Executive metrics and compiler stats
│   │   ├── Analyze.tsx           # Workflow file upload and diagnostic logs
│   │   ├── Remediate.tsx         # Side-by-side diff preview and mutation actions
│   │   ├── Pipeline.tsx          # Real-time debugger view of stages 1-8
│   │   ├── Certification.tsx     # Pass certificate detail page
│   │   ├── Docs.tsx              # Research specs, pipeline steps, and glossary
│   │   └── Settings.tsx          # Configuration inputs
│   ├── routes/                   # Routing configuration
│   │   ├── router.tsx            # React Router v6 setup
│   │   └── ProtectedRoute.tsx    # Auth placeholder routing wrapper
│   ├── services/                 # Backend API services
│   │   └── api/
│   │       ├── client.ts         # Axios instance and interceptors
│   │       ├── analyze.ts        # POST /analyze wrapper
│   │       ├── remediate.ts      # POST /remediate wrapper
│   │       ├── verify.ts         # POST /verify wrapper
│   │       ├── pipeline.ts       # POST /pipeline wrapper
│   │       ├── health.ts         # GET /health wrapper
│   │       └── version.ts        # GET /version wrapper
│   ├── store/                    # Zustands state stores
│   │   ├── theme.ts              # Dark/light mode switcher state
│   │   ├── pipeline.ts           # Execution step state
│   │   ├── scan.ts               # Active scan records and payload selection
│   │   └── settings.ts           # Configuration controls
│   ├── hooks/                    # TanStack Query and custom hook files
│   │   ├── api/
│   │   │   ├── useAnalyze.ts
│   │   │   ├── usePipeline.ts
│   │   │   ├── useVerify.ts
│   │   │   └── useHealth.ts
│   │   └── ui/
│   │       ├── useTheme.ts
│   │       └── useSidebar.ts
│   ├── providers/                # App wrapper context providers
│   │   ├── QueryProvider.tsx     # React Query setup
│   │   ├── ThemeProvider.tsx     # Dark mode provider
│   │   └── RouterProvider.tsx    # Route router provider
│   ├── types/                    # Domain TypeScript models
│   │   ├── analysis.ts           # Taint findings and diagnostic types
│   │   ├── pipeline.ts           # Stages 1-8 status definitions
│   │   ├── verification.ts       # Stage 8 verification reports
│   │   ├── compiler.ts           # AST/CST metrics definitions
│   │   └── api.ts                # API request/response types
│   ├── lib/                      # Standard utility modules
│   │   ├── utils.ts              # cn helper (clsx + tailwind-merge)
│   │   ├── constants.ts          # Static labels and stage models
│   │   ├── format.ts             # String/byte formattings
│   │   └── theme.ts              # Design tokens and style systems
│   ├── styles/
│   │   └── global.css            # Tailwind directives and root styles
│   └── main.tsx                  # Vite setup entry point
└── tailwind.config.js            # Tailwind tokens and config
```

---

## 3. Navigation and Routing Model

Routing is configured via React Router v6 using lazy-loaded route declarations to optimize bundle sizes.

```
                  [ Layout ] (App Frame Shell)
                      │
     ┌────────────────┼────────────────┬────────────────┐
     ▼                ▼                ▼                ▼
[ Dashboard ]     [ Analyze ]     [ Remediate ]    [ Pipeline ]
(GET /health)    (POST /analyze) (POST /remediate) (POST /pipeline)
     │                                                  │
     ▼                                                  ▼
[ Certification ]                                [ Documentation ]
(POST /verify)                                   (Static markdown)
```

### Route Index Definitions
* `/`: Dashboard
* `/analyze`: Workflow Analysis (upload and diagnostic reporting)
* `/remediate`: Remediation Preview (side-by-side code diffs)
* `/pipeline`: Compiler Pipeline (live stages 1-8 status debugger)
* `/certification`: Certification Report (Stage 8 verification passes)
* `/docs`: Documentation
* `/settings`: Settings

---

## 4. Component Hierarchy and Composition

```
Layout (Sidebar + Navbar)
 ├── Dashboard
 │    ├── Card (Compiler Stats: AST nodes, Expressions found)
 │    ├── Card (Verification Status: Health score)
 │    └── Card (Recent Analyses table)
 ├── Analyze
 │    ├── UploadArea (Dropzone / Text Area inputs)
 │    ├── Card (Vulnerability details)
 │    └── Table (Diagnostic findings list)
 ├── Remediate
 │    ├── CodeDiff (Side-by-side PR-style editor comparing original/mutated YAML)
 │    ├── Card (Remediation Strategy: details on generated env variables)
 │    └── PipelineTimeline (Current stage debugger tracker)
 ├── Pipeline
 │    ├── ExecutionPipeline (Stage visualization pipeline graph)
 │    ├── SystemHealth (Memory, CPU, and nodes-per-second logs)
 │    └── ExecutionLog (Terminal log outputs)
 ├── Certification
 │    ├── VerificationChecks (Validation pass passes list: syntax, semantics, formats, etc.)
 │    └── Card (Certification Report status badges)
 └── Documentation
      └── DocViewer (Markdown rendering engine)
```

---

## 5. State Management Blueprint

We separate state management into three layers to keep state clear and maintainable:

1. **Server State (TanStack Query)**:
   * Handles caching, background updates, loading states, retry rules, and API interactions.
   * `useQuery` caches dashboard metrics, health checks, and versions.
   * `useMutation` handles workflow analysis, remediation previews, and verification requests.
2. **Global Client State (Zustand)**:
   * **Theme Store (`store/theme.ts`)**: Controls dark/light modes. Defaults to dark mode.
   * **Scan Store (`store/scan.ts`)**: Tracks the selected file payload and the current analysis context.
   * **Pipeline Store (`store/pipeline.ts`)**: Stores steps, compiler timestamps, and diagnostic findings for the pipeline execution log.
3. **Form State (React Hook Form + Zod)**:
   * Handles YAML text submissions and settings forms.
   * Validates form inputs on the client before making API requests.

---

## 6. API Communication Layer

Axios handles HTTP requests, utilizing request and response interceptors to catch errors and inject headers:

### Backend API Integration Mapping

| Page / Component | Action | Backend Endpoint | Request Model | Response Model |
| :--- | :--- | :--- | :--- | :--- |
| **Global / Navbar** | Health check | `GET /health` | None | `HealthStatus` |
| **Global / Navbar** | Version lookup | `GET /version` | None | `VersionDetails` |
| **Workflow Analysis** | Upload/Analyze | `POST /analyze` | `{ file_content: string }` | `AnalysisResponse` |
| **Remediation Preview** | Plan patches | `POST /remediate` | `{ file_content: string }` | `RemediationResponse` |
| **Certification Report**| Run verification | `POST /verify` | `{ original: string, remediated: string }` | `VerificationResponse` |
| **Compiler Pipeline** | Debug stages | `POST /pipeline` | `{ file_content: string }` | `PipelineResponse` |

### Interceptor & Error Handling Strategy
* **Request Interceptor**: Adds api version headers (e.g. `X-Api-Version: 1.0.0`) and formats content types.
* **Response Interceptor**: Intercepts error response status codes (e.g. 500, 422 validation errors) and transforms them into standard `AppError` models with user-facing messages.

---

## 7. Future Scalability and Google Stitch Compatibility

* **Stitch-ready primitives**: The UI layout utilizes components from shadcn/ui. Component structures are designed to be Stitch-friendly, using standard Tailwind classes and consistent styling tokens to simplify future component generation.
* **Component Portability**: The `CodeDiff` and `PipelineTimeline` components are isolated from the routing context. This allows them to be reused in other developer environments, such as a VS Code extension pane or a CI check dashboard widget.
