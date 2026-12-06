from typing import Any
from app.db.supabase_client import get_supabase, new_id, now_iso, read_local_db, write_local_db


def create_lead(url: str, icp_offer: str) -> dict[str, Any]:
    sb = get_supabase()
    row = {
        "id": new_id(),
        "url": url,
        "company_name": url,
        "icp_offer": icp_offer,
        "dossier": None,
        "fit_score": None,
        "fit_label": None,
        "score_breakdown": None,
        "pain_points": None,
        "pitch_angle": None,
        "created_at": now_iso(),
    }
    if sb:
        res = sb.table("leads").insert({"id": row["id"], "url": url, "icp_offer": icp_offer}).execute()
        return res.data[0]

    db = read_local_db()
    db["leads"].insert(0, row)
    write_local_db(db)
    return row


def update_lead_dossier(lead_id: str, dossier: dict[str, Any]) -> None:
    sb = get_supabase()
    patch = {"company_name": dossier.get("company_name") or "", "dossier": dossier}
    if sb:
        sb.table("leads").update(patch).eq("id", lead_id).execute()
        return
    db = read_local_db()
    for lead in db["leads"]:
        if lead["id"] == lead_id:
            lead.update(patch)
            break
    write_local_db(db)


def update_lead_score(lead_id: str, score: dict[str, Any]) -> None:
    sb = get_supabase()
    patch = {
        "fit_score": score["fit_score"],
        "fit_label": score["fit_label"],
        "score_breakdown": score["breakdown"],
        "pain_points": score["top_pain_points"],
        "pitch_angle": score["recommended_pitch_angle"],
    }
    if sb:
        sb.table("leads").update(patch).eq("id", lead_id).execute()
        return
    db = read_local_db()
    for lead in db["leads"]:
        if lead["id"] == lead_id:
            lead.update(patch)
            break
    write_local_db(db)


def list_leads() -> list[dict[str, Any]]:
    sb = get_supabase()
    if sb:
        leads = (
            sb.table("leads")
            .select("id,url,company_name,icp_offer,fit_score,fit_label,created_at")
            .order("created_at", desc=True)
            .execute()
            .data
        )
        drafts = sb.table("outreach_drafts").select("lead_id,status").execute().data
    else:
        db = read_local_db()
        leads = db["leads"]
        drafts = db["outreach_drafts"]

    status_by_lead: dict[str, str] = {}
    for d in drafts:
        lid = d["lead_id"]
        if d["status"] == "approved":
            status_by_lead[lid] = "approved"
        elif lid not in status_by_lead:
            status_by_lead[lid] = "pending_approval"

    out = []
    for l in leads:
        item = dict(l)
        item["approval_status"] = status_by_lead.get(l["id"], "pending_approval")
        out.append(item)
    return out


def get_lead(lead_id: str) -> dict[str, Any] | None:
    sb = get_supabase()
    if sb:
        res = sb.table("leads").select("*").eq("id", lead_id).limit(1).execute()
        return res.data[0] if res.data else None
    db = read_local_db()
    return next((l for l in db["leads"] if l["id"] == lead_id), None)
