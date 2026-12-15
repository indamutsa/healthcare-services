import logging
from collections.abc import Iterator
from contextlib import contextmanager, nullcontext
from typing import Any, Literal

from langfuse import Langfuse
from langfuse.langchain import CallbackHandler
from llama_index.core.instrumentation import get_dispatcher
from llama_index.core.instrumentation.event_handlers.base import BaseEventHandler
from llama_index.core.instrumentation.events.retrieval import RetrievalEndEvent
from opentelemetry.sdk.trace import TracerProvider
from pydantic_ai import Agent
from pydantic_ai.models.instrumented import InstrumentationSettings

from common.config import Settings

logger = logging.getLogger(__name__)


def _mask(data: Any, **_: Any) -> Any:
    return "[redacted]" if data is not None else None


class RetrievalEvents(BaseEventHandler):
    client: Any

    def handle(self, event: Any, **_: Any) -> None:
        if isinstance(event, RetrievalEndEvent):
            self.client.update_current_span(metadata={"retrieved_chunks": len(event.nodes)})


class Tracing:
    def __init__(self, client: Langfuse | None = None, public_key: str | None = None):
        self.client = client
        self.public_key = public_key

    def callbacks(self) -> list[CallbackHandler]:
        return [CallbackHandler(public_key=self.public_key)] if self.client else []

    @contextmanager
    def request(self) -> Iterator[str | None]:
        if self.client is None:
            yield None
        else:
            with self.client.start_as_current_span(name="clinical-rag.ask") as span:
                yield span.trace_id

    def retrieval(self):
        if self.client is None:
            return nullcontext()
        return self.client.start_as_current_span(name="llamaindex.retrieve")

    def mcp_tool(self, name: str):
        if self.client is None:
            return nullcontext()
        return self.client.start_as_current_span(name=f"mcp.{name}")

    def evaluation(self, trace_id: str):
        if self.client is None:
            return nullcontext()
        return self.client.start_as_current_span(
            name="clinical-rag.evaluate", trace_context={"trace_id": trace_id},
        )

    def score(
        self,
        trace_id: str,
        name: str,
        value: float,
        data_type: Literal["BOOLEAN", "NUMERIC"],
        comment: str | None = None,
    ) -> None:
        if self.client is None:
            return
        try:
            self.client.create_score(
                trace_id=trace_id, name=name, value=value, data_type=data_type, comment=comment,
            )
        except Exception as exc:
            logger.warning("Could not publish Langfuse score %s (%s)", name, type(exc).__name__)


@contextmanager
def configure_tracing(settings: Settings) -> Iterator[Tracing]:
    if not settings.langfuse_public_key or not settings.langfuse_secret_key:
        logger.info("Langfuse tracing disabled because project keys are missing")
        yield Tracing()
        return

    provider = TracerProvider()
    client = Langfuse(
        public_key=settings.langfuse_public_key,
        secret_key=settings.langfuse_secret_key,
        host=settings.langfuse_host,
        tracer_provider=provider,
        mask=_mask,
    )
    Agent.instrument_all(InstrumentationSettings(tracer_provider=provider, include_content=False))
    dispatcher = get_dispatcher()
    events = RetrievalEvents(client=client)
    dispatcher.add_event_handler(events)
    try:
        yield Tracing(client, settings.langfuse_public_key)
    finally:
        dispatcher.event_handlers.remove(events)
        Agent.instrument_all(False)
        client.flush()
        provider.shutdown()
