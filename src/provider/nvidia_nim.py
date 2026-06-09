from __future__ import annotations

from langchain_nvidia_ai_endpoints import ChatNVIDIA

from app.config import Settings


def build_nvidia_nim_model(settings: Settings) -> ChatNVIDIA:
    """Build NVIDIA NIM model using ChatNVIDIA."""
    if not settings.nvidia_api_key:
        raise ValueError("NVIDIA_API_KEY is required for provider=nvidia_nim")

    return ChatNVIDIA(
        model=settings.model,
        api_key=settings.nvidia_api_key,
        temperature=settings.temperature,
        top_p=0.95,  # Adjusted for better consistency
        max_tokens=1024,  # Reduced from 16384 → 2048 → 1024 for faster response
        timeout=300,  # Increased from 120 to 300 for NVIDIA endpoint slowness
    )
