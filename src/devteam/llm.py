"""Model factory (provider-agnostic)."""

from __future__ import annotations

from langchain.chat_models import init_chat_model
from langchain_core.language_models import BaseChatModel

from devteam.config import Settings


def get_llm(settings: Settings) -> BaseChatModel:
    if settings.demo_mode:
        from devteam.demo import DemoLLM

        return DemoLLM()  # type: ignore[return-value]
    return init_chat_model(
        settings.llm_model,
        model_provider=settings.llm_provider,
        temperature=settings.llm_temperature,
        max_retries=3,
        timeout=180,
    )
