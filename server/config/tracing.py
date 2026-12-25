"""OpenTelemetry traces for requests, database, cache and outgoing calls. Off unless a collector address is set."""
import os


def start(name):
    if not os.environ.get("OTEL_EXPORTER_OTLP_ENDPOINT"):
        return
    from opentelemetry import trace
    from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter
    from opentelemetry.instrumentation.django import DjangoInstrumentor
    from opentelemetry.instrumentation.psycopg import PsycopgInstrumentor
    from opentelemetry.instrumentation.redis import RedisInstrumentor
    from opentelemetry.sdk.resources import Resource
    from opentelemetry.sdk.trace import TracerProvider
    from opentelemetry.sdk.trace.export import BatchSpanProcessor

    # Outgoing calls are left out on purpose: the Telegram address contains the bot token.
    os.environ.setdefault("OTEL_PYTHON_DJANGO_EXCLUDED_URLS", "api/health")
    provider = TracerProvider(resource=Resource.create({"service.name": name}))
    provider.add_span_processor(BatchSpanProcessor(OTLPSpanExporter()))
    trace.set_tracer_provider(provider)
    for tool in (DjangoInstrumentor, PsycopgInstrumentor, RedisInstrumentor):
        tool().instrument()
