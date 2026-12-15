import asyncio
from typing import Literal
from typing import TypeVar

from pydantic import BaseModel, Field
from pydantic_ai import Agent
from pydantic_ai.models.openai import OpenAIModel
from pydantic_ai.providers.openai import OpenAIProvider

from app.prompts import ROUTE_PROMPT, SQL_PROMPT
from common.config import Settings

Route = Literal["sql", "docs", "both"]
Output = TypeVar("Output", bound=BaseModel)


class RouteDecision(BaseModel):
    route: Route
    reason: str = Field(min_length=1)


class SQLQuery(BaseModel):
    sql: str = Field(min_length=1)
    tables: list[str]
    explanation: str = Field(min_length=1)


def build_agents(settings: Settings) -> tuple[Agent[None, RouteDecision], Agent[None, SQLQuery]]:
    if not settings.litellm_master_key:
        raise ValueError("LITELLM_MASTER_KEY must be set")

    model = OpenAIModel(
        settings.llm_model_alias,
        provider=OpenAIProvider(
            base_url=settings.litellm_api_base(),
            api_key=settings.litellm_master_key,
        ),
    )
    return (
        Agent(model, output_type=RouteDecision, system_prompt=ROUTE_PROMPT, output_retries=2),
        Agent(model, output_type=SQLQuery, system_prompt=SQL_PROMPT, output_retries=2),
    )


def run_agent(agent: Agent[None, Output], prompt: str, loop: asyncio.AbstractEventLoop) -> Output:
    # Sync graph workers share an async model client on the service event loop.
    return asyncio.run_coroutine_threadsafe(agent.run(prompt), loop).result().output
