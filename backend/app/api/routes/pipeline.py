from fastapi import APIRouter, Depends, Request
from app.schemas.pipeline import PipelineResponse
from app.compiler.service import CompilerService
from app.api.dependencies import get_compiler_service
from app.utils.parser import parse_pipeline_payload

router = APIRouter()

@router.post(
    "/pipeline",
    response_model=PipelineResponse,
    summary="Execute Stages 1-8 Pipeline",
    description="Orchestrates the full compilation, security verification, transformation, serialization and certification passes (Stages 1-8). Supports both JSON body and multipart file upload.",
)
async def pipeline_route(
    request: Request,
    compiler_service: CompilerService = Depends(get_compiler_service),
) -> PipelineResponse:
    payload = await parse_pipeline_payload(request)
    return compiler_service.pipeline(payload)
