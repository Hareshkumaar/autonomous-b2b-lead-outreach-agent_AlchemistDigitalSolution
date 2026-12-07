import time
from typing import Callable, TypeVar
from langchain_google_genai import ChatGoogleGenerativeAI
from app.config import settings

T = TypeVar("T")

FALLBACK_MODELS = (
    "gemini-3.5-flash-lite",
    "gemini-3.1-flash-lite",
    "gemini-3.5-flash",
)


def get_llm(temperature: float = 0.2, model_name: str | None = None) -> ChatGoogleGenerativeAI:
    if not settings.gemini_api_key:
        raise RuntimeError("GEMINI_API_KEY is not set in environment variables.")
    return ChatGoogleGenerativeAI(
        model=model_name or settings.gemini_model,
        google_api_key=settings.gemini_api_key,
        temperature=temperature,
        timeout=20.0,
        max_retries=0,
    )


def _is_retryable_or_model_err(exc: Exception) -> bool:
    msg = str(exc).lower()
    return any(
        code in msg
        for code in (
            "429",
            "503",
            "404",
            "not_found",
            "resourceexhausted",
            "unavailable",
            "rate",
            "timeout",
            "deadline",
        )
    )


def invoke_llm(temperature: float, call_fn: Callable[[ChatGoogleGenerativeAI], T]) -> T:
    """Invoke primary Gemini model and fail over quickly across fallback models on 503/404/timeout."""
    candidates: list[str] = []
    for name in (settings.gemini_model, *FALLBACK_MODELS):
        if name and name not in candidates:
            candidates.append(name)

    last_exc: Exception | None = None
    for idx, model_name in enumerate(candidates):
        llm = get_llm(temperature=temperature, model_name=model_name)
        try:
            return call_fn(llm)
        except Exception as exc:
            last_exc = exc
            if not _is_retryable_or_model_err(exc) or idx == len(candidates) - 1:
                raise
            time.sleep(0.5)
    raise last_exc  # pragma: no cover


def invoke_with_retry(fn: Callable[[], T], max_attempts: int = 2) -> T:
    """Retry transient Gemini errors briefly without multi-minute stalls."""
    delay = 1.0
    last_exc: Exception | None = None
    for attempt in range(max_attempts):
        try:
            return fn()
        except Exception as exc:
            last_exc = exc
            if not _is_retryable_or_model_err(exc) or attempt == max_attempts - 1:
                raise
            time.sleep(delay)
            delay *= 2
    raise last_exc  # pragma: no cover
