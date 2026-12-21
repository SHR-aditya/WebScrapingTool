import os
from pathlib import Path
from dotenv import load_dotenv

from .base import BaseLLMProvider


BASE_DIR = Path(__file__).resolve().parent.parent

load_dotenv(BASE_DIR / ".env")


def get_llm_provider() -> BaseLLMProvider:

    provider = os.getenv(
        "LLM_PROVIDER", "gemini"
    ).strip().lower()

    model = os.getenv("LLM_MODEL")

    if not model:
        raise ValueError("LLM_MODEL is missing.")

    if provider == "gemini":

        from .gemini_provider import GeminiProvider

        api_key = os.getenv("GEMINI_API_KEY")

        if not api_key:
            raise ValueError(
                "GEMINI_API_KEY is missing."
            )

        return GeminiProvider(
            api_key=api_key,
            model=model
        )

    raise ValueError(
        f"Unsupported LLM provider: {provider}"
    )