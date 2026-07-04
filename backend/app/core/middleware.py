import time
import uuid
from fastapi import Request
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import Response
from app.core.logging import log_structured_info

class RequestIdMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next) -> Response:
        request_id = request.headers.get("X-Request-ID") or str(uuid.uuid4())
        request.state.request_id = request_id
        
        response: Response = await call_next(request)
        response.headers["X-Request-ID"] = request_id
        return response

class ExecutionTimingMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next) -> Response:
        start_time = time.perf_counter()
        request_id = getattr(request.state, "request_id", "unknown")
        
        response: Response = await call_next(request)
        
        process_time = (time.perf_counter() - start_time) * 1000.0  # in ms
        response.headers["X-Process-Time"] = f"{process_time:.2f}ms"
        
        # Log structured request summary
        log_structured_info(
            message=f"Request completed: {request.method} {request.url.path}",
            endpoint=request.url.path,
            execution_time_ms=process_time,
            request_id=request_id,
            status_code=response.status_code,
        )
        return response
