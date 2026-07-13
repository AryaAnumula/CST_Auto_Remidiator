import sys
import time
from pathlib import Path
from contextlib import asynccontextmanager

# Add parent workspace `src` to sys.path so cst_auto_remediator can be imported out-of-the-box
workspace_src = Path(__file__).resolve().parents[2] / "src"
if str(workspace_src) not in sys.path:
    sys.path.insert(0, str(workspace_src))

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware

from app.core.config import settings
from app.core.exceptions import register_exception_handlers
from app.core.middleware import RequestIdMiddleware, ExecutionTimingMiddleware
from app.api.router import api_router

@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup: Record startup timestamp
    app.state.start_time = time.time()
    yield
    # Shutdown: Clean up resources if any

app = FastAPI(
    title=settings.PROJECT_NAME,
    description=(
        "Production-grade orchestration API backend for the CST Auto-Remediator. "
        "Deterministic parsing, concrete syntax tree manipulation, semantic analysis, "
        "transformation, serialization, and verification for GitHub Actions workflows."
    ),
    version=settings.API_VERSION,
    lifespan=lifespan,
    docs_url="/docs",
    redoc_url="/redoc",
)

# Exception handlers registration
register_exception_handlers(app)

# Middlewares (order of execution is bottom-to-top for standard ASGI middlewares)
app.add_middleware(ExecutionTimingMiddleware)
app.add_middleware(RequestIdMiddleware)
app.add_middleware(GZipMiddleware, minimum_size=1000)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.BACKEND_CORS_ORIGINS,
    allow_origin_regex=r"https?://(localhost|127\.0\.0\.1)(:\d+)?",
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Mount API Routers
app.include_router(api_router, prefix=settings.API_V1_STR)
