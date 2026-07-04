from typing import List, Optional
from pydantic import BaseModel
from app.schemas.common import CamelCaseModel

class PipelineRequest(CamelCaseModel):
    file_content: str
    file_name: Optional[str] = "workflow.yml"

class StageExecution(BaseModel):
    stage: int
    name: str
    status: str  # "NOT_STARTED" | "PENDING" | "RUNNING" | "COMPLETED" | "SKIPPED" | "BLOCKED" | "FAILED"
    duration_ms: float
    reason: Optional[str] = None
    logs: List[str]

class CompilerDecision(BaseModel):
    syntaxState: str  # "VALID" | "INVALID"
    analysisState: str  # "SAFE" | "REMEDIATE" | "BAILOUT"
    transformationState: str  # "NONE" | "MUTATIONS_PLANNED" | "SKIPPED"
    verificationState: str  # "NOT_RUN" | "VERIFIED" | "CERTIFIED"
    reason: Optional[str] = None

class PipelineMetrics(BaseModel):
    linesParsed: int
    stepsFound: int
    expressionsFound: int
    untrustedFound: int
    mutationsPlanned: int
    compilationTimeMs: float
    verificationTimeMs: float

class PipelineResponse(BaseModel):
    success: bool
    stages: List[StageExecution]
    decision: CompilerDecision
    metrics: PipelineMetrics
