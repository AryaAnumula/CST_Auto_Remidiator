from fastapi import APIRouter, Depends, Request
from app.schemas.verify import VerifyResponse
from app.compiler.service import CompilerService
from app.api.dependencies import get_compiler_service
from app.utils.parser import parse_verify_payload

router = APIRouter()

@router.post(
    "/verify",
    response_model=VerifyResponse,
    summary="Verify Remediation Outcomes",
    description="Compares original and remediated workflow YAML inputs to verify semantic and structural correctness. Supports JSON payload or two uploaded files.",
)
async def verify_workflow_route(
    request: Request,
    compiler_service: CompilerService = Depends(get_compiler_service),
) -> VerifyResponse:
    payload = await parse_verify_payload(request)
    return compiler_service.verify(payload)
