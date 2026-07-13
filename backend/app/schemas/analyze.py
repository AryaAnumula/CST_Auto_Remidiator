from typing import List, Optional
from pydantic import BaseModel
from app.schemas.common import CamelCaseModel

class AnalyzeRequest(CamelCaseModel):
    file_content: str
    file_name: str

class DiagnosticEntry(BaseModel):
    file: str
    job_id: str
    step: int
    step_id: Optional[str] = None
    action: str
    reason: Optional[str] = None
    env_var_added: Optional[str] = None
    expression_text: str
    classification: str
    scalar_type: str
    start_offset: int
    end_offset: int
    
    # Extended coordinates for UI
    startOffset: int
    endOffset: int
    line: int
    column: int
    expressionLength: int
    stepIndex: int
    jobId: str

class AnalyzeMetrics(BaseModel):
    expression_count: int
    trusted_count: int
    untrusted_count: int
    bailout_count: int
    
    # camelCase versions
    expressionCount: int
    trustedCount: int
    untrustedCount: int
    bailoutCount: int

class AnalyzeResponse(CamelCaseModel):
    file: str
    decision: str  # "SAFE" | "REMEDIATE" | "BAILOUT"
    diagnostics: List[DiagnosticEntry]
    metrics: AnalyzeMetrics
