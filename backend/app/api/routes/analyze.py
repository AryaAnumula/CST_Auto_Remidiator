from fastapi import APIRouter, Depends, Request
from app.schemas.analyze import AnalyzeResponse
from app.compiler.service import CompilerService
from app.api.dependencies import get_compiler_service
from app.utils.parser import parse_analyze_payload

router = APIRouter()

@router.post(
    "/analyze",
    response_model=AnalyzeResponse,
    summary="Analyze Workflow Security",
    description="Analyzes GitHub Actions workflow YAML for security vulnerabilities. Supports both JSON body and multipart file upload.",
)
async def analyze_workflow_route(
    request: Request,
    compiler_service: CompilerService = Depends(get_compiler_service),
) -> AnalyzeResponse:
    payload = await parse_analyze_payload(request)
    try:
        from pathlib import Path
        Path("C:/Users/user/.gemini/antigravity-ide/scratch/received_payload.yml").write_text(payload.file_content, encoding="utf-8")
    except Exception:
        pass
    return compiler_service.analyze(payload)
