from pydantic_settings import BaseSettings
from typing import List

class Settings(BaseSettings):
    API_V1_STR: str = "/api/v1"
    PROJECT_NAME: str = "CST Auto-Remediator API"
    BACKEND_CORS_ORIGINS: List[str] = [
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:3000",
        "http://127.0.0.1:3000",
    ]
    MAX_FILE_SIZE: int = 2 * 1024 * 1024  # 2 MB
    COMPILER_VERSION: str = "1.0.0"
    API_VERSION: str = "1.0.0"

    class Config:
        case_sensitive = True

settings = Settings()
