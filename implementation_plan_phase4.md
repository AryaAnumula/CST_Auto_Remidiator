# Implementation Plan - Phase 4 Integration (Revised)

This implementation plan incorporates the structural improvements and the new **Reports** workspace page requested for Phase 4.

## Revised Architecture & Data Flow

We introduce the concept of an **Analysis Session** (`sessionId`), which is generated when a file is ingested and carried through all subsequent API orchestration calls via the custom header `X-Session-ID`.

```mermaid
graph TD
    A[React Frontend] -->|HTTP REST + X-Session-ID| B[FastAPI Backend]
    B -->|Local Python Calls| C[Compiler Core]
    subgraph Analysis Session Lifecycle
        S1[Session Created on Ingest]
        S2[Analyze API]
        S3[Pipeline API]
        S4[Remediate API]
        S5[Verify API]
        S1 --> S2 --> S3 --> S4 --> S5
    end
```

## Enhancement Integration

### 1. Job Queue State & Progress Bar
- **Transitions**: `Idle` -> `Queued` -> `Running` -> `Finished` / `Failed`.
- **States**: `Uploading...` -> `Analyzing...` -> `Transforming...` -> `Verifying...` -> `Done`.
- **Visuals**: A smooth CSS progress bar reflecting current compile pipeline sub-phases.

### 2. Backend Health Polling & Global Status Banner
- **Polling**: React Query queries `/health` with a `refetchInterval` of 25 seconds.
- **Visual**: A persistent header or dashboard banner displaying `🟢 Backend Connected` or `🔴 Backend Offline` dynamically.

### 3. Global Request Cancellation
- Implement `AbortController` in Axios API calls. Any subsequent load of a new file cancels active in-flight analysis/pipeline requests to prevent race conditions.

### 4. File History
- **Persistence**: Store the last 10 analyzed files in `localStorage`.
- **UI**: Render a "Recent Workflows" component on the dashboard/analyze page to reload historical files with a single click.

### 5. Download Bundle & Reports Page
- **Bundle**: A single `.json` file containing all five workspace elements (original YAML, remediated YAML, verification JSON, analysis JSON, pipeline timeline).
- **Reports Workspace**: A new `/reports` page layout containing JSON inspector viewers, a unified diff display, pipeline timeline stats, and bundle export triggers.

### 6. Checklist Verification UI
- Display individual verification checks:
  - `✔ Syntax` (Stage 1-2 parsing validation)
  - `✔ Semantic` (Stage 3-4 schema/position mapping validation)
  - `✔ Formatting` (lossless comment & spacing conservation checks)
  - `✔ Security` (sink taint checks)
  - `✔ Invariants` (Stage 8 node COW invariance certifications)

### 7. Pipeline Sequential Animation
- Sequentially animate stages (Stage 1 -> 8) in the UI, timing them in relation to execution durations returned by the backend.

### 8. Session Tracing & Debug Timelines
- Log every user/compiler action with a millisecond timestamp in a global execution logs timeline.

### 9. Central React Hooks
- Refactor direct service invocations into custom React hooks (`useAnalyze`, `usePipeline`, `useVerify`, `useRemediate`, `useHealth`).

---

## Proposed Changes

### Core API, Config & Hooks
- Modify [compiler.ts](file:///c:/CST/frontend/src/config/compiler.ts): Set `COMPILER_MODE` to `"real"`.
- Modify [settings.ts](file:///c:/CST/frontend/src/store/settings.ts): Default `backendUrl` to `http://localhost:8000/api/v1`.
- Modify [client.ts](file:///c:/CST/frontend/src/services/api/client.ts): Dynamically read `baseURL` from local storage. Add session header injection. Catch request Aborts. Cache header info.
- Add central React Query hooks:
  - `useAnalyze`
  - `usePipeline`
  - `useVerify`
  - `useRemediate`
  - `useHealth`
  - `useVersion`

### State Management
- Modify [scan.ts](file:///c:/CST/frontend/src/store/scan.ts): Track `sessionId`, `jobQueueState`, `progressState`, `fileHistory`, `requestTimeline`.
- Modify [pipeline.ts](file:///c:/CST/frontend/src/store/pipeline.ts): Streamline real backend execution data without random simulated timers.

### Components & Routes
- Create [DeveloperPanel.tsx](file:///c:/CST/frontend/src/components/ui/DeveloperPanel.tsx).
- Create [Reports.tsx](file:///c:/CST/frontend/src/pages/Reports.tsx) page.
- Modify [router.tsx](file:///c:/CST/frontend/src/routes/router.tsx): Include `/reports` path. Implement lazy-loading.
- Modify [Sidebar.tsx](file:///c:/CST/frontend/src/components/layout/Sidebar.tsx): Add Reports page nav item.
- Modify [Dashboard.tsx](file:///c:/CST/frontend/src/pages/Dashboard.tsx): Health banner polling, file history shortcuts, uptime details.
- Modify [Analyze.tsx](file:///c:/CST/frontend/src/pages/Analyze.tsx): Upload filters, cancellation logic, progress tracking.
- Modify [Pipeline.tsx](file:///c:/CST/frontend/src/pages/Pipeline.tsx): Timing animation, compiler decision info.
- Modify [Remediate.tsx](file:///c:/CST/frontend/src/pages/Remediate.tsx): Unified diff views, download bundle trigger.
- Modify [Certification.tsx](file:///c:/CST/frontend/src/pages/Certification.tsx): Checklist style verification cards, VERxxx diagnostic lists.
- Modify [Layout.tsx](file:///c:/CST/frontend/src/components/layout/Layout.tsx): Global offline banner alert.

---

## Verification Plan
1. Run `pytest` and `pytest backend/tests` to confirm full backend conformance.
2. Run `npm run lint` and `npm run build` in the frontend path to ensure code builds.
3. Test end-to-end user actions (Upload -> Analyze -> Pipeline -> Remediate -> Verify -> Export Report) manually.
