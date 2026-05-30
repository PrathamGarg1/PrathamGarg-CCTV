"""Structured logging middleware."""

import json
import logging
import time
import uuid
from typing import Callable

from fastapi import Request, Response
from starlette.middleware.base import BaseHTTPMiddleware

logger = logging.getLogger("store_intelligence")
logging.basicConfig(level=logging.INFO)


class TraceMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        trace_id = str(uuid.uuid4())
        request.state.trace_id = trace_id
        start = time.perf_counter()

        store_id = request.path_params.get("store_id")
        event_count = getattr(request.state, "event_count", 0)

        response = await call_next(request)
        latency_ms = round((time.perf_counter() - start) * 1000, 2)

        log_entry = {
            "trace_id": trace_id,
            "store_id": store_id,
            "endpoint": request.url.path,
            "method": request.method,
            "latency_ms": latency_ms,
            "event_count": event_count,
            "status_code": response.status_code,
        }
        logger.info(json.dumps(log_entry))
        response.headers["X-Trace-Id"] = trace_id
        return response
