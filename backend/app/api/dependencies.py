from app.compiler.service import CompilerService
from app.compiler.adapter import RealCompilerService

def get_compiler_service() -> CompilerService:
    """Dependency provider for CompilerService, yielding stateless RealCompilerService."""
    return RealCompilerService()
