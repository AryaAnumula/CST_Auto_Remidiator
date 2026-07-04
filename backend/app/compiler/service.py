from abc import ABC, abstractmethod
from app.schemas.analyze import AnalyzeRequest, AnalyzeResponse
from app.schemas.remediate import RemediateRequest, RemediateResponse
from app.schemas.verify import VerifyRequest, VerifyResponse
from app.schemas.pipeline import PipelineRequest, PipelineResponse

class CompilerService(ABC):
    """Abstract interface defining required compiler orchestration operations."""

    @abstractmethod
    def analyze(self, request: AnalyzeRequest) -> AnalyzeResponse:
        pass

    @abstractmethod
    def remediate(self, request: RemediateRequest) -> RemediateResponse:
        pass

    @abstractmethod
    def verify(self, request: VerifyRequest) -> VerifyResponse:
        pass

    @abstractmethod
    def pipeline(self, request: PipelineRequest) -> PipelineResponse:
        pass
