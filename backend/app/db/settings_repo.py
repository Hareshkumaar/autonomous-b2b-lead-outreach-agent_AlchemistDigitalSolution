from typing import Any
from app.db.supabase_client import get_supabase, now_iso, read_local_db, write_local_db

EMPTY_SETTINGS = {"offer": "", "industries": "", "notes": "", "senderName": ""}


def get_settings() -> dict[str, Any]:
    sb = get_supabase()
    if sb:
        try:
            res = sb.table("icp_settings").select("*").eq("id", "default").limit(1).execute()
            if res.data:
                row = res.data[0]
                return {
                    "offer": row.get("offer") or "",
                    "industries": row.get("industries") or "",
                    "notes": row.get("notes") or "",
                    "senderName": row.get("sender_name") or "",
                }
            return dict(EMPTY_SETTINGS)
        except Exception:
            # Fallback if icp_settings table hasn't been created in Supabase yet
            try:
                leads = sb.table("leads").select("icp_offer").order("created_at", desc=True).limit(1).execute().data
                if leads and leads[0].get("icp_offer"):
                    return {**EMPTY_SETTINGS, "offer": leads[0]["icp_offer"]}
            except Exception:
                pass
            return dict(EMPTY_SETTINGS)

    db = read_local_db()
    saved = db.get("icp_settings")
    if isinstance(saved, dict):
        return {
            "offer": saved.get("offer") or "",
            "industries": saved.get("industries") or "",
            "notes": saved.get("notes") or "",
            "senderName": saved.get("sender_name") or "",
        }
    return dict(EMPTY_SETTINGS)


def save_settings(offer: str, industries: str, notes: str, sender_name: str) -> dict[str, Any]:
    payload = {
        "id": "default",
        "offer": offer,
        "industries": industries,
        "notes": notes,
        "sender_name": sender_name,
        "updated_at": now_iso(),
    }
    sb = get_supabase()
    if sb:
        res = sb.table("icp_settings").upsert(payload, on_conflict="id").execute()
        row = res.data[0]
        return {
            "offer": row.get("offer") or "",
            "industries": row.get("industries") or "",
            "notes": row.get("notes") or "",
            "senderName": row.get("sender_name") or "",
        }

    db = read_local_db()
    db["icp_settings"] = payload
    write_local_db(db)
    return {
        "offer": offer,
        "industries": industries,
        "notes": notes,
        "senderName": sender_name,
    }
