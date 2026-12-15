from functools import cached_property
from typing import Any, Literal

from llama_index.core import Settings as LlamaSettings, VectorStoreIndex
from llama_index.core.vector_stores import MetadataFilter, MetadataFilters
from llama_index.embeddings.huggingface import HuggingFaceEmbedding
from llama_index.vector_stores.postgres import PGVectorStore
from sqlalchemy.engine import URL
from typing_extensions import TypedDict

from common.config import Settings

SourceType = Literal["protocol", "record"]


class Chunk(TypedDict):
    text: str
    metadata: dict[str, Any]
    score: float | None


class ClinicalRetriever:
    def __init__(self, settings: Settings, reader_url: URL):
        self.settings = settings
        self.reader_url = reader_url

    @cached_property
    def index(self) -> VectorStoreIndex:
        settings = self.settings
        store = PGVectorStore.from_params(
            connection_string=self.reader_url.render_as_string(hide_password=False),
            async_connection_string=self.reader_url.set(drivername="postgresql+asyncpg").render_as_string(
                hide_password=False,
            ),
            schema_name=settings.vector_schema,
            table_name=settings.vector_table,
            embed_dim=settings.embed_dim,
            perform_setup=False,
        )
        LlamaSettings.llm = None
        embedding = HuggingFaceEmbedding(model_name=settings.embed_model, device="cpu")
        return VectorStoreIndex.from_vector_store(store, embed_model=embedding)

    def retrieve(self, question: str, k: int, source_type: SourceType | None = None) -> list[Chunk]:
        filters = None
        if source_type is not None:
            filters = MetadataFilters(filters=[MetadataFilter(key="source_type", value=source_type)])
        retriever = self.index.as_retriever(similarity_top_k=k, filters=filters)
        return [
            {"text": hit.node.get_content(), "metadata": hit.node.metadata, "score": hit.score}
            for hit in retriever.retrieve(question)
        ]
