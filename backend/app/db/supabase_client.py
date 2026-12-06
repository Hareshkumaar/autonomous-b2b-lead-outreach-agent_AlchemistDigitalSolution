import json
import os
import threading
from datetime import datetime, timezone
from uuid import uuid4
from app.config import settings

_lock = threading.Lock()
_supabase_instance = None


def get_supabase():
    """Return server-only Supabase client if configured, otherwise None (local JSON fallback)."""
    global _supabase_instance
    if not settings.has_supabase:
        return None
    if _supabase_instance is None:
        from supabase import create_client

        _supabase_instance = create_client(settings.supabase_url, settings.supabase_service_role_key)
    return _supabase_instance


def new_id() -> str:
    return str(uuid4())


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def read_local_db() -> dict:
    with _lock:
        if not os.path.exists(settings.local_db_path):
            return {"leads": [], "agent_runs": [], "outreach_drafts": []}
        try:
            with open(settings.local_db_path, "r", encoding="utf-8") as f:
                data = json.load(f)
                for k in ("leads", "agent_runs", "outreach_drafts"):
                    data.setdefault(k, [])
                return data
        except Exception:
            return {"leads": [], "agent_runs": [], "outreach_drafts": []}


def write_local_db(data: dict) -> None:
    with _lock:
        with open(settings.local_db_path, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
