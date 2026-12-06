import time
from typing import Callable, TypeVar
from langchain_google_genai import ChatGoogleGenerativeAI
from app.config import settings

T = TypeVar("T")


def get_llm(temperature: float = 0.2) -> ChatGoogleGenerativeAI:
    if not settings.gemini_api_key:
        raise RuntimeError("GEMINI_API_KEY is not set in environment variables.")
    return ChatGoogleGenerativeAI(
        model=settings.gemini_model,
        google_api_key=settings.gemini_api_key,
        temperature=temperature,
    )


def invoke_with_retry(fn: Callable[[], T], max_attempts: int = 3) -> T:
    """Retry transient Gemini 429 / 503 errors with backoff."""
    delay = 1.5
    last_exc: Exception | None = None
    for attempt in range(max_attempts):
        try:
            return fn()
        except Exception as exc:
            last_exc = exc
            msg = str(exc).lower()
            is_transient = any(code in msg for code in ("429", "503", "resourceexhausted", "unavailable", "rate"))
            if not is_transient or attempt == max_attempts - 1:
                raise
            time.sleep(delay)
            delay *= 2
    raise last_exc  # pragma: no cover
