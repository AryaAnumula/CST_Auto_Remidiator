from fastapi import APIRouter, Depends, Request
from app.schemas.remediate import RemediateResponse
from app.compiler.service import CompilerService
from app.api.dependencies import get_compiler_service
from app.utils.parser import parse_remediate_payload

router = APIRouter()

@router.post(
    "/remediate",
    response_model=RemediateResponse,
    summary="Remediate Workflow",
    description="Remediates untrusted command injection expressions in GitHub Actions workflow YAML. Supports both JSON body and multipart file upload.",
)
async def remediate_workflow_route(
    request: Request,
    compiler_service: CompilerService = Depends(get_compiler_service),
) -> RemediateResponse:
    payload = await parse_remediate_payload(request)
    return compiler_service.remediate(payload)
