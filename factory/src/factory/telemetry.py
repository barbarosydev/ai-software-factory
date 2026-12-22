"""Sends traces of the workflow and the agents to Arize Phoenix, without any prompt text."""

from openinference.instrumentation.pydantic_ai import OpenInferenceSpanProcessor
from opentelemetry import trace
from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace.export import BatchSpanProcessor, SpanExporter
from pydantic_ai import Agent
from pydantic_ai.models.instrumented import InstrumentationSettings
from temporalio.contrib.opentelemetry import ReplaySafeTracerProvider, create_tracer_provider

PROJECT = "ai-software-factory"


def phoenix_exporter(url: str) -> SpanExporter:
    return OTLPSpanExporter(endpoint=f"{url}/v1/traces", timeout=5)


def setup_tracing(exporter: SpanExporter) -> ReplaySafeTracerProvider:
    """Trace every agent. The provider is replay-safe: a replayed workflow adds no second span."""
    provider = create_tracer_provider(
        resource=Resource.create({"service.name": PROJECT, "openinference.project.name": PROJECT})
    )
    # The first processor adds the attributes Phoenix reads, so it must run before the export.
    provider.add_span_processor(OpenInferenceSpanProcessor())
    provider.add_span_processor(BatchSpanProcessor(exporter))
    trace.set_tracer_provider(provider)
    Agent.instrument_all(
        InstrumentationSettings(
            tracer_provider=provider, include_content=False, include_binary_content=False
        )
    )
    return provider
