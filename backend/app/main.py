import json
import httpx
from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import Response, StreamingResponse
from pydantic import BaseModel, Field

from app.agent.nodes.outreach_agent import regenerate_single_draft
from app.agent.orchestrator import run_lead_research_stream
from app.config import settings
from app.db.drafts_repo import approve_lead_drafts, get_draft, list_drafts_by_lead, update_draft
from app.db.leads_repo import get_lead, list_leads
from app.db.runs_repo import get_latest_run
from app.db.settings_repo import get_settings, save_settings
from app.schemas.icp import IcpInput
from app.schemas.outreach import ApproveRequest, DraftPatchRequest, RegenerateRequest
from app.utils.csv_export import build_lead_csv

app = FastAPI(title="Lead Copilot API", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class RunRequest(BaseModel):
    url: str = Field(..., min_length=3)
    icp: IcpInput
    sender_name: str = "Alex"


class BatchRunRequest(BaseModel):
    urls: list[str] = Field(..., min_length=1, max_length=5)
    icp: IcpInput
    sender_name: str = "Alex"


class SettingsRequest(BaseModel):
    offer: str = ""
    industries: str = ""
    notes: str = ""
    senderName: str = ""


@app.get("/api/settings")
def api_get_settings():
    return {"settings": get_settings()}


@app.put("/api/settings")
def api_save_settings(req: SettingsRequest):
    try:
        saved = save_settings(
            offer=req.offer.strip(),
            industries=req.industries.strip(),
            notes=req.notes.strip(),
            sender_name=req.senderName.strip(),
        )
        return {"settings": saved}
    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail=f"Failed to save settings to Supabase (run supabase/schema.sql if icp_settings table is missing): {exc}",
        )


@app.get("/api/health")
def health():
    return {
        "ok": True,
        "model": settings.gemini_model,
        "gemini_configured": bool(settings.gemini_api_key),
        "supabase_configured": settings.has_supabase,
        "tavily_configured": bool(settings.tavily_api_key),
    }


SSE_HEADERS = {
    "Cache-Control": "no-cache, no-transform",
    "X-Accel-Buffering": "no",
    "Connection": "keep-alive",
}


@app.post("/api/runs")
def start_run(req: RunRequest):
    gen = run_lead_research_stream(
        url=req.url.strip(),
        icp_offer=req.icp.offer.strip(),
        icp_industries=(req.icp.industries or "").strip(),
        icp_notes=(req.icp.notes or "").strip(),
        sender_name=req.sender_name.strip() or "Alex",
    )
    return StreamingResponse(gen, media_type="text/event-stream", headers=SSE_HEADERS)


@app.post("/api/runs/batch")
def start_batch_run(req: BatchRunRequest):
    urls = [u.strip() for u in req.urls if u.strip()]
    if not urls or len(urls) > 5:
        raise HTTPException(status_code=400, detail="Batch accepts between 1 and 5 URLs.")

    def batch_gen():
        for idx, target_url in enumerate(urls):
            for chunk in run_lead_research_stream(
                url=target_url,
                icp_offer=req.icp.offer.strip(),
                icp_industries=(req.icp.industries or "").strip(),
                icp_notes=(req.icp.notes or "").strip(),
                sender_name=req.sender_name.strip() or "Alex",
                lead_index=idx,
            ):
                yield chunk
        yield f"data: {json.dumps({'type': 'batch_completed', 'data': {'count': len(urls)}})}\n\n"

    return StreamingResponse(batch_gen(), media_type="text/event-stream", headers=SSE_HEADERS)


@app.get("/api/leads")
def api_list_leads():
    return {"leads": list_leads()}


@app.get("/api/leads/{lead_id}")
def api_get_lead(lead_id: str):
    lead = get_lead(lead_id)
    if not lead:
        raise HTTPException(status_code=404, detail="Lead not found.")
    run = get_latest_run(lead_id)
    drafts = list_drafts_by_lead(lead_id)
    return {"lead": lead, "run": run, "drafts": drafts}


@app.patch("/api/drafts/{draft_id}")
def api_patch_draft(draft_id: str, req: DraftPatchRequest):
    updated = update_draft(draft_id, req.subject, req.body)
    if not updated:
        raise HTTPException(status_code=404, detail="Draft not found.")
    return {"draft": updated}


@app.post("/api/drafts/{draft_id}/regenerate")
def api_regenerate_draft(draft_id: str, req: RegenerateRequest):
    draft = get_draft(draft_id)
    if not draft:
        raise HTTPException(status_code=404, detail="Draft not found.")
    lead = get_lead(draft["lead_id"])
    if not lead:
        raise HTTPException(status_code=404, detail="Parent lead not found.")

    score = {
        "fit_score": lead.get("fit_score"),
        "fit_label": lead.get("fit_label"),
        "breakdown": lead.get("score_breakdown"),
        "top_pain_points": lead.get("pain_points"),
        "recommended_pitch_angle": lead.get("pitch_angle"),
    }
    rewritten = regenerate_single_draft(
        dossier=lead.get("dossier") or {},
        score=score,
        channel=draft["channel"],
        current_subject=draft.get("subject") or "",
        current_body=draft.get("body") or "",
        feedback=req.feedback.strip(),
    )
    updated = update_draft(
        draft_id,
        rewritten.get("subject") if draft["channel"] in ("cold_email", "followup_email") else "",
        rewritten["body"],
        feedback=req.feedback.strip(),
    )
    return {"draft": updated}


@app.post("/api/drafts/approve")
def api_approve_drafts(req: ApproveRequest):
    drafts = list_drafts_by_lead(req.lead_id)
    if not drafts:
        raise HTTPException(status_code=404, detail="No drafts found for lead.")
    if any(not (d.get("body") or "").strip() for d in drafts):
        raise HTTPException(status_code=400, detail="Cannot approve while a draft body is empty.")

    approved = approve_lead_drafts(req.lead_id)
    lead = get_lead(req.lead_id)

    # Optional non-blocking webhook dispatch
    if settings.webhook_url and lead:
        try:
            with httpx.Client(timeout=4.0) as client:
                client.post(settings.webhook_url, json={"lead": lead, "drafts": approved})
        except Exception:
            pass

    return {"approved": True, "drafts": approved}


@app.get("/api/leads/{lead_id}/export")
def api_export_lead(lead_id: str, format: str = Query("json", pattern="^(csv|json)$")):
    lead = get_lead(lead_id)
    if not lead:
        raise HTTPException(status_code=404, detail="Lead not found.")
    drafts = list_drafts_by_lead(lead_id)
    if not drafts or any(d.get("status") != "approved" for d in drafts):
        raise HTTPException(status_code=400, detail="All drafts must be approved before exporting.")

    if format == "csv":
        csv_text = build_lead_csv(lead, drafts)
        return Response(
            content=csv_text,
            media_type="text/csv",
            headers={"Content-Disposition": f'attachment; filename="lead-{lead_id[:8]}.csv"'},
        )

    payload = {
        "company": lead.get("company_name"),
        "url": lead.get("url"),
        "fit_score": lead.get("fit_score"),
        "fit_label": lead.get("fit_label"),
        "pitch_angle": lead.get("pitch_angle"),
        "dossier": lead.get("dossier"),
        "drafts": [
            {"channel": d["channel"], "subject": d.get("subject"), "body": d["body"], "status": d["status"]}
            for d in drafts
        ],
    }
    return Response(
        content=json.dumps(payload, indent=2, ensure_ascii=False),
        media_type="application/json",
        headers={"Content-Disposition": f'attachment; filename="lead-{lead_id[:8]}.json"'},
    )
