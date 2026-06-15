"""
Observability: Prometheus metrics + OpenTelemetry traces.

- Metrics: a small, robust middleware records request count + latency per
  route and exposes them at /metrics (Prometheus scrapes this). It reads the
  already-matched route via request.scope, so it never iterates app.routes
  (which breaks with newer FastAPI versions).
- Traces: OpenTelemetry auto-instruments FastAPI (incoming requests) and httpx
  (outgoing calls to MCP / Keycloak), exported via OTLP to Tempo. Only enabled
  if OTEL_EXPORTER_OTLP_ENDPOINT is set.
"""

import logging
import os
import time

from fastapi import FastAPI
from prometheus_client import CONTENT_TYPE_LATEST, Counter, Histogram, generate_latest
from starlette.requests import Request
from starlette.responses import Response

logger = logging.getLogger("healthcare")

REQUESTS = Counter(
    "http_requests_total",
    "Total HTTP requests",
    ["method", "status", "handler"],
)
LATENCY = Histogram(
    "http_request_duration_seconds",
    "HTTP request latency (seconds)",
    ["method", "handler"],
)


def setup_observability(app: FastAPI) -> None:
    # ---- metrics (always on) ----
    @app.middleware("http")
    async def _metrics_middleware(request: Request, call_next):
        if request.url.path == "/metrics":
            return await call_next(request)

        start = time.perf_counter()
        status = 500
        try:
            response = await call_next(request)
            status = response.status_code
            return response
        finally:
            route = request.scope.get("route")
            # safe: no route iteration
            handler = getattr(route, "path", request.url.path)
            elapsed = time.perf_counter() - start
            REQUESTS.labels(request.method, str(status), handler).inc()
            LATENCY.labels(request.method, handler).observe(elapsed)

    @app.get("/metrics", include_in_schema=False)
    def metrics():
        return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)

    # ---- traces (only if an OTLP endpoint is configured) ----
    endpoint = os.getenv("OTEL_EXPORTER_OTLP_ENDPOINT")
    if not endpoint:
        logger.info("OTEL endpoint not set — tracing disabled")
        return

    try:
        from opentelemetry import trace
        from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter
        from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor
        from opentelemetry.instrumentation.httpx import HTTPXClientInstrumentor
        from opentelemetry.sdk.resources import Resource
        from opentelemetry.sdk.trace import TracerProvider
        from opentelemetry.sdk.trace.export import BatchSpanProcessor

        provider = TracerProvider(resource=Resource.create(
            {"service.name": "healthcare-backend"}))
        provider.add_span_processor(
            BatchSpanProcessor(OTLPSpanExporter(
                endpoint=f"{endpoint}/v1/traces"))
        )
        trace.set_tracer_provider(provider)

        FastAPIInstrumentor.instrument_app(app, excluded_urls="metrics")
        HTTPXClientInstrumentor().instrument()
        logger.info("OpenTelemetry tracing enabled -> %s", endpoint)
    except Exception as exc:  # never let observability break the app
        logger.warning("Tracing setup failed (continuing without it): %s", exc)
