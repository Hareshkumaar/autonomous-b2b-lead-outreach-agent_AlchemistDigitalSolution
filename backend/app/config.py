import os
from dataclasses import dataclass
from urllib.parse import urlparse
from dotenv import load_dotenv

load_dotenv()


def _clean_supabase_url(raw: str) -> str:
    val = raw.strip().rstrip("/")
    if not val:
        return ""
    parsed = urlparse(val)
    if parsed.scheme and parsed.netloc:
        return f"{parsed.scheme}://{parsed.netloc}"
    return val


def _resolve_gemini_model(raw: str) -> str:
    val = raw.strip()
    # Auto-upgrade deprecated/overloaded preview default to fast stable flash-lite
    if not val or val == "gemini-3.1-flash-lite-preview":
        return "gemini-3.5-flash-lite"
    return val


@dataclass(frozen=True)
class Settings:
    gemini_api_key: str = os.getenv("GEMINI_API_KEY", "").strip()
    gemini_model: str = _resolve_gemini_model(os.getenv("GEMINI_MODEL", ""))
    supabase_url: str = _clean_supabase_url(os.getenv("SUPABASE_URL", ""))
    supabase_service_role_key: str = os.getenv("SUPABASE_SERVICE_ROLE_KEY", "").strip()
    tavily_api_key: str = os.getenv("TAVILY_API_KEY", "").strip()
    webhook_url: str = os.getenv("WEBHOOK_URL", "").strip()
    local_db_path: str = os.getenv(
        "LOCAL_DB_PATH",
        os.path.join(os.path.dirname(os.path.dirname(__file__)), ".local_db.json"),
    )

    @property
    def has_supabase(self) -> bool:
        return bool(self.supabase_url and self.supabase_service_role_key and "your-project" not in self.supabase_url)


settings = Settings()
