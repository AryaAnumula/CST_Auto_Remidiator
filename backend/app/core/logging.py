import logging
import json
from typing import Any, Dict

# Setup logging configuration
logger = logging.getLogger("cst_backend")
logger.setLevel(logging.INFO)

if not logger.handlers:
    handler = logging.StreamHandler()
    formatter = logging.Formatter(
        "[%(asctime)s] %(levelname)s in %(module)s: %(message)s"
    )
    handler.setFormatter(formatter)
    logger.addHandler(handler)

def log_structured_info(
    message: str,
    endpoint: str = None,
    execution_time_ms: float = None,
    request_id: str = None,
    status_code: int = None,
    error: str = None,
    extra: Dict[str, Any] = None,
):
    """Logs structured information in JSON format, preventing leakage of workflow YAML content."""
    payload = {
        "message": message,
    }
    if endpoint:
        payload["endpoint"] = endpoint
    if execution_time_ms is not None:
        payload["execution_time_ms"] = execution_time_ms
    if request_id:
        payload["request_id"] = request_id
    if status_code is not None:
        payload["status_code"] = status_code
    if error:
        payload["error"] = error
    if extra:
        # Remove any fields that could leak workflow file content
        safe_extra = {k: v for k, v in extra.items() if k not in ("file_content", "yaml_text", "original_yaml", "remediated_yaml")}
        payload.update(safe_extra)

    logger.info(json.dumps(payload))
