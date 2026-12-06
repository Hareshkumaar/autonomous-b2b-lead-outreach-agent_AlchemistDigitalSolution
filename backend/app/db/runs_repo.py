from typing import Any
from app.db.supabase_client import get_supabase, new_id, now_iso, read_local_db, write_local_db


def create_run(lead_id: str) -> dict[str, Any]:
    sb = get_supabase()
    row = {
        "id": new_id(),
        "lead_id": lead_id,
        "status": "running",
        "steps": [],
        "total_latency_ms": None,
        "error": None,
        "created_at": now_iso(),
    }
    if sb:
        res = sb.table("agent_runs").insert({"id": row["id"], "lead_id": lead_id, "status": "running", "steps": []}).execute()
        return res.data[0]
    db = read_local_db()
    db["agent_runs"].insert(0, row)
    write_local_db(db)
    return row


def append_step(run_id: str, step: dict[str, Any]) -> None:
    sb = get_supabase()
    if sb:
        current = sb.table("agent_runs").select("steps").eq("id", run_id).limit(1).execute().data
        steps = list(current[0]["steps"] or []) if current else []
        steps.append(step)
        sb.table("agent_runs").update({"steps": steps}).eq("id", run_id).execute()
        return
    db = read_local_db()
    for r in db["agent_runs"]:
        if r["id"] == run_id:
            r.setdefault("steps", []).append(step)
            break
    write_local_db(db)


def finish_run(
    run_id: str,
    status: str,
    total_latency_ms: int,
    error: str | None = None,
    steps: list[dict[str, Any]] | None = None,
) -> None:
    sb = get_supabase()
    patch: dict[str, Any] = {"status": status, "total_latency_ms": total_latency_ms, "error": error}
    if steps is not None:
        patch["steps"] = steps
    if sb:
        sb.table("agent_runs").update(patch).eq("id", run_id).execute()
        return
    db = read_local_db()
    for r in db["agent_runs"]:
        if r["id"] == run_id:
            r.update(patch)
            break
    write_local_db(db)


def get_latest_run(lead_id: str) -> dict[str, Any] | None:
    sb = get_supabase()
    if sb:
        res = sb.table("agent_runs").select("*").eq("lead_id", lead_id).order("created_at", desc=True).limit(1).execute()
        return res.data[0] if res.data else None
    db = read_local_db()
    return next((r for r in db["agent_runs"] if r["lead_id"] == lead_id), None)
