from typing import Any
from app.db.supabase_client import get_supabase, new_id, now_iso, read_local_db, write_local_db


def create_drafts_for_lead(lead_id: str, outreach: dict[str, Any]) -> list[dict[str, Any]]:
    rows = [
        {"channel": "cold_email", "subject": outreach["cold_email"]["subject"], "body": outreach["cold_email"]["body"]},
        {"channel": "followup_email", "subject": outreach["followup_email"]["subject"], "body": outreach["followup_email"]["body"]},
        {"channel": "linkedin_note", "subject": "", "body": outreach["linkedin"]["connection_note"]},
        {"channel": "linkedin_dm", "subject": "", "body": outreach["linkedin"]["dm"]},
    ]
    sb = get_supabase()
    if sb:
        payload = [
            {
                "id": new_id(),
                "lead_id": lead_id,
                "channel": r["channel"],
                "subject": r["subject"],
                "body": r["body"],
                "status": "pending_approval",
                "version": 1,
            }
            for r in rows
        ]
        return sb.table("outreach_drafts").insert(payload).execute().data

    db = read_local_db()
    created = []
    for r in rows:
        item = {
            "id": new_id(),
            "lead_id": lead_id,
            "channel": r["channel"],
            "subject": r["subject"],
            "body": r["body"],
            "status": "pending_approval",
            "version": 1,
            "feedback": None,
            "approved_at": None,
            "created_at": now_iso(),
        }
        db["outreach_drafts"].append(item)
        created.append(item)
    write_local_db(db)
    return created


def list_drafts_by_lead(lead_id: str) -> list[dict[str, Any]]:
    order = {"cold_email": 0, "followup_email": 1, "linkedin_note": 2, "linkedin_dm": 3}
    sb = get_supabase()
    if sb:
        rows = sb.table("outreach_drafts").select("*").eq("lead_id", lead_id).execute().data
    else:
        db = read_local_db()
        rows = [d for d in db["outreach_drafts"] if d["lead_id"] == lead_id]
    return sorted(rows, key=lambda r: order.get(r["channel"], 99))


def get_draft(draft_id: str) -> dict[str, Any] | None:
    sb = get_supabase()
    if sb:
        res = sb.table("outreach_drafts").select("*").eq("id", draft_id).limit(1).execute()
        return res.data[0] if res.data else None
    db = read_local_db()
    return next((d for d in db["outreach_drafts"] if d["id"] == draft_id), None)


def update_draft(draft_id: str, subject: str | None, body: str, feedback: str | None = None) -> dict[str, Any] | None:
    existing = get_draft(draft_id)
    if not existing:
        return None
    next_ver = int(existing.get("version") or 1) + 1
    patch = {
        "subject": existing.get("subject", "") if subject is None else subject,
        "body": body,
        "version": next_ver,
        "status": "pending_approval",
    }
    if feedback is not None:
        patch["feedback"] = feedback

    sb = get_supabase()
    if sb:
        return sb.table("outreach_drafts").update(patch).eq("id", draft_id).execute().data[0]

    db = read_local_db()
    for d in db["outreach_drafts"]:
        if d["id"] == draft_id:
            d.update(patch)
            write_local_db(db)
            return d
    return None


def approve_lead_drafts(lead_id: str) -> list[dict[str, Any]]:
    ts = now_iso()
    sb = get_supabase()
    if sb:
        return (
            sb.table("outreach_drafts")
            .update({"status": "approved", "approved_at": ts})
            .eq("lead_id", lead_id)
            .execute()
            .data
        )
    db = read_local_db()
    updated = []
    for d in db["outreach_drafts"]:
        if d["lead_id"] == lead_id:
            d["status"] = "approved"
            d["approved_at"] = ts
            updated.append(d)
    write_local_db(db)
    return updated
