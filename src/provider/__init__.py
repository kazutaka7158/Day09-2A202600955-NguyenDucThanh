from __future__ import annotations

from langchain_core.language_models.chat_models import BaseChatModel

from app.config import Settings
# from provider.anthropic import build_anthropic_model
from provider.custom import build_custom_model
from provider.gemini import build_gemini_model
from provider.nvidia_nim import build_nvidia_nim_model
from provider.ollama import build_ollama_model
from provider.openai import build_openai_model
from provider.openrouter import build_openrouter_model


def get_chat_model(settings: Settings) -> BaseChatModel:
    builders = {
        # "anthropic": build_anthropic_model,
        "gemini": build_gemini_model,
        "openai": build_openai_model,
        "openrouter": build_openrouter_model,
        "ollama": build_ollama_model,
        "nvidia_nim": build_nvidia_nim_model,
        "custom": build_custom_model,
    }
    try:
        builder = builders[settings.provider]
    except KeyError as exc:
        raise ValueError(f"Unsupported provider: {settings.provider}") from exc
    return builder(settings)
