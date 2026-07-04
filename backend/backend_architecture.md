# CST Auto-Remediator - Backend Architecture Documentation

This document describes the design, code structure, request lifecycles, and security considerations of the production FastAPI backend.

---

## 1. Folder Structure

The backend directory contains the following component layers, adhering to Clean Architecture principles:

```
backend/
├── app/
│   ├── api/                  # PRESENTATION LAYER
│   │   ├── routes/           # Endpoint route handlers
│   │   │   ├── analyze.py
│   │   │   ├── health.py
│   │   │   ├── pipeline.py
│   │   │   ├── remediate.py
│   │   │   ├── verify.py
│   │   │   └── version.py
│   │   ├── dependencies.py   # Dependency injection providers
│   │   └── router.py         # Main api router aggregator
│   │
│   ├── core/                 # INFRASTRUCTURE & FRAMEWORK CORE
│   │   ├── config.py         # Application settings (CORS, file limits)
│   │   ├── exceptions.py     # Centralized exception handlers
│   │   ├── logging.py        # Structured logging configuration
│   │   └── middleware.py     # Request ID and execution timing middlewares
│   │
│   ├── compiler/             # APPLICATION ADAPTER LAYER
│   │   ├── adapter.py        # RealCompilerService implementation
│   │   ├── mapper.py         # Data mapping (AST/coordinates to schemas)
│   │   └── service.py        # CompilerService abstract interface
│   │
│   ├── schemas/              # PYDANTIC MODEL SCHEMAS
│   │   ├── analyze.py
│   │   ├── common.py
│   │   ├── health.py
│   │   ├── pipeline.py
│   │   ├── remediate.py
│   │   └── verify.py
│   │
│   └── main.py               # FastAPI application bootstrapper
│
├── tests/                    # COMPREHENSIVE INTEGRATION TESTS
│   ├── conftest.py           # Pytest shared fixtures and setup
│   ├── test_analyze.py
│   ├── test_errors.py
│   ├── test_health.py
│   ├── test_pipeline.py
│   ├── test_remediate.py
│   ├── test_validation.py
│   ├── test_verify.py
│   └── test_version.py
│
└── requirements.txt          # Python dependencies
```

---

## 2. Clean Architecture Boundaries

```
      [ Client Request ]
              │
              ▼
    ┌──────────────────┐
    │  FastAPI Routes  │ (Presentation Layer)
    └─────────┬────────┘
              │ (Depends on Interface)
              ▼
    ┌──────────────────┐
    │ CompilerService  │ (Application Interface Boundary)
    └─────────┬────────┘
              │ (Stateless Execution)
              ▼
    ┌──────────────────┐
    │ CompilerAdapter  │ (Adapter Layer)
    └────┬─────────┬───┘
         │         │
         │         ├──────────────────────────┐
         ▼         ▼                          ▼
   ┌───────────┐ ┌───────────────────┐ ┌───────────────┐
   │  Ingestion│ │ Stages 1–8 Core  │ │ Verifier Core │ (Compiler Package)
   └───────────┘ └───────────────────┘ └───────────────┘
```

The layers enforce clean separation:
1. **Presentation Layer**: Exposes endpoint routing, CORS configuration, compression, request tracing, and manual HTTP content parsing. Knows nothing about compiler implementations; it only depends on the abstract `CompilerService` interface.
2. **Application Interface Layer**: `CompilerService` acts as a ports-and-adapters boundary, isolating the FastAPI framework from raw compiler components.
3. **Compiler Adapter Layer**: `RealCompilerService` runs compiler actions. It is completely **stateless**. It converts incoming text streams into workspace temp files, triggers compiler steps, aggregates metrics, and captures exit reasons.
4. **Compiler Mapping Layer**: `mapper.py` decodes compiler-specific Python structures (e.g. `ReportEntry` dataclasses) into the strongly-typed Pydantic schemas needed by the API, calculating Monaco-compatible line/column coordinates.

---

## 3. Dependency Graph

- FastAPI routes depend on `get_compiler_service()` from `app.api.dependencies`.
- `dependencies.py` instantiates `RealCompilerService` from `app.compiler.adapter` which inherits from `CompilerService`.
- `adapter.py` imports compiler functions from the external package (`cst_auto_remediator`) and relies on `mapper.py` for conversion.
- `mapper.py` imports types from `app.schemas`.
- This ensures dependencies point inward: framework layers depend on abstractions, and compiler adapters shield compiler internals from routes.

---

## 4. Request and Response Lifecycles

### Request Phase
1. An incoming request crosses the ASGI boundary.
2. **Request ID Middleware** extracts or generates a unique UUID, attaching it to `request.state.request_id` and ensuring its propagation.
3. **Execution Timing Middleware** initiates a high-resolution performance stopwatch.
4. The request matches an API route (e.g., `/analyze`).
5. Route handlers invoke parser helpers in `app.utils.parser` which decode payloads:
   - If `Content-Type` is `multipart/form-data`, it reads files and checks MIME configurations.
   - If `Content-Type` is `application/json`, it validates keys and maps custom camelCase or snake_case inputs.
   - Triggers standard `422` validation errors for missing parameters or `400` for empty inputs.

### Execution Phase
1. Route handlers call the injected `CompilerService` instance.
2. The adapter constructs a temporary in-memory environment, maps values, runs compiler stages 1-8 sequentially, captures execution timing, and feeds structured results into the mapping layer.

### Response Phase
1. `mapper.py` constructs output schemas, populating both standard snake_case keys and extended camelCase coordinates (`line`, `column`, `startOffset`, `endOffset`, `expressionLength`, `stepIndex`, `jobId`).
2. The endpoint handler serializes the response.
3. Middleware appends custom tracing headers `X-Request-ID` and `X-Process-Time`.
4. GZip compression applies dynamically to payloads larger than 1000 bytes.
5. The response is returned to the client.

---

## 5. Centralized Error Handling

Exceptions are caught globally by handlers defined in `app.core.exceptions.py`:
- **`CSTAPIException` (400)**: Used for functional compiler errors (empty payloads, files >2MB, invalid UTF-8 encoding, or unsupported content types).
- **`RequestValidationError` (422)**: Catches invalid JSON schemas and missing properties, generating descriptive validation paths.
- **`Exception` (500)**: Catches unexpected crashes, logs full traceback summaries under a unique `request_id`, and returns a safe sanitized payload to the client.

---

## 6. Security Considerations

- **No Workflow Content Logging**: Under no circumstances does the logging infrastructure output workflow source contents. The structured log payload cleans input arguments, logging only file metadata (file size, filename, endpoint path, error codes, timings).
- **Hard Payload Size Caps**: Rejects payloads exceeding 2MB before passing inputs to parser libraries, preventing memory exhaust attacks (such as YAML bomb expansions).
- **Strict Content Validation**: Enforces MIME validation to prevent processing binaries, executables, or random media configurations.
- **Stateless Adaption**: Files are isolated in unique temporary OS paths and deleted automatically when requests complete, preventing cross-request leaks or dirty storage residues.
