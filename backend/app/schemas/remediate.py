from typing import List, Optional, Dict, Any
from pydantic import BaseModel
from app.schemas.common import CamelCaseModel

class RemediateRequest(CamelCaseModel):
    file_content: str
    file_name: Optional[str] = "workflow.yml"

class RemediateContext(BaseModel):
    original_yaml: str
    remediated_yaml: str
    original_cst: Optional[Any] = None
    remediated_cst: Optional[Any] = None

class RemediateResponse(BaseModel):
    original_yaml: str
    remediated_yaml: str
    report: List[Dict[str, Any]]
    diff_summary: str
    mutation_summary: str
    download_filename: str
    context: Optional[RemediateContext] = None
