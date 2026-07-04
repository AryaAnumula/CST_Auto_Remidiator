from typing import List
from app.schemas.common import CamelCaseModel

class HealthResponse(CamelCaseModel):
    status: str = "healthy"
    compiler_version: str
    api_version: str
    uptime_seconds: int
    stages: int = 8
    verification_enabled: bool = True
    mode: str = "production"

class VersionResponse(CamelCaseModel):
    compiler_version: str
    api_version: str
    supported_stages: List[int] = [1, 2, 3, 4, 5, 6, 7, 8]
    supported_formats: List[str] = ["yaml"]
    verification: bool = True
