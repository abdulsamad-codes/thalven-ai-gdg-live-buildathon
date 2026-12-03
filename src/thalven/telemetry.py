"""OpenTelemetry tracing setup for Thalven AI (Cloud Trace export & sanitized span attributes)."""

from __future__ import annotations

from contextlib import contextmanager
from typing import Iterator

from thalven.security.regex_guardrails import redact_sensitive_patterns


def get_tracer(service_name: str = "thalven-ai"):
    """Return an OpenTelemetry tracer if opentelemetry-api is installed, else a no-op stub."""
    try:
        from opentelemetry import trace
        from opentelemetry.sdk.resources import Resource
        from opentelemetry.sdk.trace import TracerProvider

        if isinstance(trace.get_tracer_provider(), trace.ProxyTracerProvider):
            provider = TracerProvider(resource=Resource.create({"service.name": service_name}))
            trace.set_tracer_provider(provider)
        return trace.get_tracer(service_name)
    except ImportError:
        return None


@contextmanager
def traced_span(name: str, tenant_id: str, user_id: str, detail: str = "") -> Iterator[None]:
    """Emit a sanitized OpenTelemetry span with tenant/user metadata."""
    tracer = get_tracer()
    if tracer is None:
        yield
        return

    with tracer.start_as_current_span(name) as span:
        span.set_attribute("thalven.tenant_id", tenant_id)
        span.set_attribute("thalven.user_id", user_id)
        if detail:
            span.set_attribute("thalven.detail", redact_sensitive_patterns(detail))
        yield
