from typing import List, Optional
from pydantic import BaseModel
from app.schemas.common import CamelCaseModel

class VerifyRequest(CamelCaseModel):
    original_yaml: str
    remediated_yaml: str

class VerificationFinding(BaseModel):
    code: str
    severity: str  # "PASS" | "FAIL" | "WARNING" | "SKIP"
    message: str
    path: Optional[str] = None

class InvariantResult(BaseModel):
    code: str
    name: str
    decision: str  # "PASS" | "FAIL" | "WARNING" | "SKIP"
    details: Optional[str] = None

class VerifyStats(BaseModel):
    total_invariants_checked: int
    passed_invariants: int
    failed_invariants: int
    execution_time_ms: float
    
    # camelCase versions
    totalInvariantsChecked: int
    passedInvariants: int
    failedInvariants: int
    executionTimeMs: float

class VerifyResponse(BaseModel):
    decision: str  # "PASS" | "FAIL" | "WARNING" | "SKIP"
    findings: List[VerificationFinding]
    invariantResults: List[InvariantResult]
    stats: VerifyStats
    summary: str
    compilerVersion: str
    verifierVersion: str
