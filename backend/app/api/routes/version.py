from fastapi import APIRouter
from app.schemas.health import VersionResponse
from app.core.config import settings

router = APIRouter()

@router.get(
    "/version",
    response_model=VersionResponse,
    summary="Get Version Info",
    description="Provides versions, supported compiler stages (1-8), supported format extensions, and verification certification capability flags.",
)
def get_version() -> VersionResponse:
    return VersionResponse(
        compiler_version=settings.COMPILER_VERSION,
        api_version=settings.API_VERSION,
        supported_stages=[1, 2, 3, 4, 5, 6, 7, 8],
        supported_formats=["yaml"],
        verification=True,
    )
