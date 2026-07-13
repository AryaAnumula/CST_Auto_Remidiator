from fastapi import APIRouter
from app.api.routes import health, version, analyze, remediate, verify, pipeline

api_router = APIRouter()

api_router.include_router(health.router, tags=["System"])
api_router.include_router(version.router, tags=["System"])
api_router.include_router(analyze.router, tags=["Compiler"])
api_router.include_router(remediate.router, tags=["Compiler"])
api_router.include_router(verify.router, tags=["Compiler"])
api_router.include_router(pipeline.router, tags=["Compiler"])
