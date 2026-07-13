from fastapi import Request
from app.core.exceptions import CSTAPIException
from app.schemas.analyze import AnalyzeRequest
from app.schemas.remediate import RemediateRequest
from app.schemas.pipeline import PipelineRequest
from app.schemas.verify import VerifyRequest

async def parse_analyze_payload(request: Request) -> AnalyzeRequest:
    """Parses request content for analyze endpoint, supporting JSON and multipart formats."""
    content_type = request.headers.get("content-type", "")
    
    if "multipart/form-data" in content_type:
        form = await request.form()
        file = form.get("file")
        if not file or not hasattr(file, "filename") or not hasattr(file, "read"):
            raise CSTAPIException(
                status_code=400,
                message="No uploaded file found.",
                code="MISSING_PAYLOAD",
            )
            
        if file.content_type and not any(ext in file.content_type for ext in ("yaml", "yml", "octet-stream", "text/plain")):
            raise CSTAPIException(
                status_code=400,
                message="Unsupported content type. Only YAML files are accepted.",
                code="UNSUPPORTED_MEDIA_TYPE",
            )
            
        content_bytes = await file.read()
        if not content_bytes:
            raise CSTAPIException(
                status_code=400,
                message="Uploaded file is empty.",
                code="EMPTY_PAYLOAD",
            )
            
        try:
            content = content_bytes.decode("utf-8")
        except UnicodeDecodeError:
            raise CSTAPIException(
                status_code=400,
                message="Uploaded file contains invalid UTF-8 encoding.",
                code="INVALID_ENCODING",
            )
        filename = file.filename or "workflow.yml"
        return AnalyzeRequest(file_content=content, file_name=filename)
        
    else:
        try:
            body = await request.json()
        except Exception:
            raise CSTAPIException(
                status_code=400,
                message="Invalid JSON payload.",
                code="VALIDATION_ERROR",
            )
            
        if not body:
            raise CSTAPIException(
                status_code=422,
                message="Empty JSON body.",
                code="VALIDATION_ERROR",
            )
            
        file_content = body.get("file_content")
        if file_content is None:
            file_content = body.get("fileContent")
            
        file_name = body.get("file_name")
        if file_name is None:
            file_name = body.get("fileName")
        if file_name is None:
            file_name = "workflow.yml"
        
        if file_content is None:
            raise CSTAPIException(
                status_code=422,
                message="Field 'file_content' is required.",
                code="VALIDATION_ERROR",
                details=[{"loc": ["body", "file_content"], "msg": "field required", "type": "value_error.missing"}]
            )
            
        return AnalyzeRequest(file_content=file_content, file_name=file_name)


async def parse_remediate_payload(request: Request) -> RemediateRequest:
    """Parses request content for remediate endpoint, supporting JSON and multipart formats."""
    content_type = request.headers.get("content-type", "")
    
    if "multipart/form-data" in content_type:
        form = await request.form()
        file = form.get("file")
        if not file or not hasattr(file, "filename") or not hasattr(file, "read"):
            raise CSTAPIException(
                status_code=400,
                message="No uploaded file found.",
                code="MISSING_PAYLOAD",
            )
            
        if file.content_type and not any(ext in file.content_type for ext in ("yaml", "yml", "octet-stream", "text/plain")):
            raise CSTAPIException(
                status_code=400,
                message="Unsupported content type. Only YAML files are accepted.",
                code="UNSUPPORTED_MEDIA_TYPE",
            )
            
        content_bytes = await file.read()
        if not content_bytes:
            raise CSTAPIException(
                status_code=400,
                message="Uploaded file is empty.",
                code="EMPTY_PAYLOAD",
            )
            
        try:
            content = content_bytes.decode("utf-8")
        except UnicodeDecodeError:
            raise CSTAPIException(
                status_code=400,
                message="Uploaded file contains invalid UTF-8 encoding.",
                code="INVALID_ENCODING",
            )
        filename = file.filename or "workflow.yml"
        return RemediateRequest(file_content=content, file_name=filename)
        
    else:
        try:
            body = await request.json()
        except Exception:
            raise CSTAPIException(
                status_code=400,
                message="Invalid JSON payload.",
                code="VALIDATION_ERROR",
            )
            
        if not body:
            raise CSTAPIException(
                status_code=422,
                message="Empty JSON body.",
                code="VALIDATION_ERROR",
            )
            
        file_content = body.get("file_content")
        if file_content is None:
            file_content = body.get("fileContent")
            
        file_name = body.get("file_name")
        if file_name is None:
            file_name = body.get("fileName")
        if file_name is None:
            file_name = "workflow.yml"
        
        if file_content is None:
            raise CSTAPIException(
                status_code=422,
                message="Field 'file_content' is required.",
                code="VALIDATION_ERROR",
                details=[{"loc": ["body", "file_content"], "msg": "field required", "type": "value_error.missing"}]
            )
            
        return RemediateRequest(file_content=file_content, file_name=file_name)


async def parse_pipeline_payload(request: Request) -> PipelineRequest:
    """Parses request content for pipeline endpoint, supporting JSON and multipart formats."""
    content_type = request.headers.get("content-type", "")
    
    if "multipart/form-data" in content_type:
        form = await request.form()
        file = form.get("file")
        if not file or not hasattr(file, "filename") or not hasattr(file, "read"):
            raise CSTAPIException(
                status_code=400,
                message="No uploaded file found.",
                code="MISSING_PAYLOAD",
            )
            
        if file.content_type and not any(ext in file.content_type for ext in ("yaml", "yml", "octet-stream", "text/plain")):
            raise CSTAPIException(
                status_code=400,
                message="Unsupported content type. Only YAML files are accepted.",
                code="UNSUPPORTED_MEDIA_TYPE",
            )
            
        content_bytes = await file.read()
        if not content_bytes:
            raise CSTAPIException(
                status_code=400,
                message="Uploaded file is empty.",
                code="EMPTY_PAYLOAD",
            )
            
        try:
            content = content_bytes.decode("utf-8")
        except UnicodeDecodeError:
            raise CSTAPIException(
                status_code=400,
                message="Uploaded file contains invalid UTF-8 encoding.",
                code="INVALID_ENCODING",
            )
        filename = file.filename or "workflow.yml"
        return PipelineRequest(file_content=content, file_name=filename)
        
    else:
        try:
            body = await request.json()
        except Exception:
            raise CSTAPIException(
                status_code=400,
                message="Invalid JSON payload.",
                code="VALIDATION_ERROR",
            )
            
        if not body:
            raise CSTAPIException(
                status_code=422,
                message="Empty JSON body.",
                code="VALIDATION_ERROR",
            )
            
        file_content = body.get("file_content")
        if file_content is None:
            file_content = body.get("fileContent")
            
        file_name = body.get("file_name")
        if file_name is None:
            file_name = body.get("fileName")
        if file_name is None:
            file_name = "workflow.yml"
        
        if file_content is None:
            raise CSTAPIException(
                status_code=422,
                message="Field 'file_content' is required.",
                code="VALIDATION_ERROR",
                details=[{"loc": ["body", "file_content"], "msg": "field required", "type": "value_error.missing"}]
            )
            
        return PipelineRequest(file_content=file_content, file_name=file_name)


async def parse_verify_payload(request: Request) -> VerifyRequest:
    """Parses request content for verify endpoint, supporting JSON and multipart formats."""
    content_type = request.headers.get("content-type", "")
    
    if "multipart/form-data" in content_type:
        form = await request.form()
        original_file = form.get("original_file")
        remediated_file = form.get("remediated_file")
        
        if original_file is None or remediated_file is None:
            raise CSTAPIException(
                status_code=400,
                message="Both 'original_file' and 'remediated_file' uploads are required.",
                code="MISSING_PAYLOAD",
            )
            
        orig_bytes = await original_file.read()
        rem_bytes = await remediated_file.read()
        
        if not orig_bytes or not rem_bytes:
            raise CSTAPIException(
                status_code=400,
                message="Uploaded files cannot be empty.",
                code="EMPTY_PAYLOAD",
            )
            
        try:
            orig_text = orig_bytes.decode("utf-8")
        except UnicodeDecodeError:
            raise CSTAPIException(
                status_code=400,
                message="Original file has invalid UTF-8 encoding.",
                code="INVALID_ENCODING",
            )
            
        try:
            rem_text = rem_bytes.decode("utf-8")
        except UnicodeDecodeError:
            raise CSTAPIException(
                status_code=400,
                message="Remediated file has invalid UTF-8 encoding.",
                code="INVALID_ENCODING",
            )
            
        return VerifyRequest(original_yaml=orig_text, remediated_yaml=rem_text)
    else:
        try:
            body = await request.json()
        except Exception:
            raise CSTAPIException(
                status_code=400,
                message="Invalid JSON payload.",
                code="VALIDATION_ERROR",
            )
            
        if not body:
            raise CSTAPIException(
                status_code=422,
                message="Empty JSON body.",
                code="VALIDATION_ERROR",
            )
            
        orig_text = body.get("original_yaml") or body.get("originalYaml")
        rem_text = body.get("remediated_yaml") or body.get("remediatedYaml")
        
        if orig_text is None or rem_text is None:
            raise CSTAPIException(
                status_code=400,
                message="Both 'original_yaml' and 'remediated_yaml' are required.",
                code="MISSING_PAYLOAD",
            )
            
        return VerifyRequest(original_yaml=orig_text, remediated_yaml=rem_text)
