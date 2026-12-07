import json
import queue
import threading
import time
from typing import Any, Generator
from app.agent.graph import build_lead_graph
from app.agent.nodes.research_agent import STEP_LABEL_BY_TOOL
from app.config import settings
from app.db.drafts_repo import create_drafts_for_lead
from app.db.leads_repo import create_lead, update_lead_dossier, update_lead_score
from app.db.runs_repo import create_run, finish_run


def _sse(event_type: str, data: dict[str, Any], lead_index: int | None = None) -> str:
    payload: dict[str, Any] = {"type": event_type, "data": data}
    if lead_index is not None:
        payload["lead_index"] = lead_index
    return f"data: {json.dumps(payload, ensure_ascii=False)}\n\n"


def run_lead_research_stream(
    url: str,
    icp_offer: str,
    icp_industries: str = "",
    icp_notes: str = "",
    sender_name: str = "Alex",
    lead_index: int | None = None,
) -> Generator[str, None, None]:
    """Stream real-time SSE events node-by-node while batching DB step writes cleanly."""
    started_at = time.time()
    lead = create_lead(url=url, icp_offer=icp_offer)
    run = create_run(lead_id=lead["id"])
    lead_id = lead["id"]
    run_id = run["id"]

    yield _sse(
        "run_started",
        {
            "lead_id": lead_id,
            "run_id": run_id,
            "url": url,
            "stages": ["Scraping", "Tech Audit", "News Lookup", "Dossier", "ICP Scoring", "Copywriting"],
        },
        lead_index,
    )

    initial_state = {
        "url": url,
        "icp_offer": icp_offer,
        "icp_industries": icp_industries,
        "icp_notes": icp_notes,
        "sender_name": sender_name or "Alex",
        "lead_id": lead_id,
        "run_id": run_id,
        "messages": [],
        "round_count": 0,
        "tool_steps": [],
        "tool_findings": [],
        "dossier": None,
        "score": None,
        "outreach": None,
        "error": None,
    }

    graph = build_lead_graph()
    step_idx = 0
    collected_steps: list[dict[str, Any]] = []
    started_labels: set[str] = {"Scraping"}

    try:
        yield _sse("step_started", {"label": "Scraping", "tool": "fetch_company_website"}, lead_index)

        q: queue.Queue[tuple[str, Any]] = queue.Queue()

        def _worker() -> None:
            try:
                for chunk in graph.stream(initial_state, stream_mode="updates"):
                    q.put(("chunk", chunk))
            except Exception as worker_exc:
                q.put(("error", worker_exc))
            finally:
                q.put(("done", None))

        threading.Thread(target=_worker, daemon=True).start()

        while True:
            try:
                kind, payload = q.get(timeout=5.0)
            except queue.Empty:
                # Keep SSE connection active across Vercel/Railway edge proxies during slower steps
                yield ": keepalive\n\n"
                continue

            if kind == "done":
                break
            if kind == "error":
                raise payload
            chunk = payload
            for node_name, update in chunk.items():
                if not isinstance(update, dict):
                    continue

                if node_name == "research_agent":
                    msgs = update.get("messages") or []
                    last_msg = msgs[-1] if msgs else None
                    tool_calls = getattr(last_msg, "tool_calls", None) or []
                    if tool_calls:
                        for call in tool_calls:
                            tool_name = call.get("name", "")
                            lbl = STEP_LABEL_BY_TOOL.get(tool_name, tool_name)
                            if lbl not in started_labels:
                                started_labels.add(lbl)
                                yield _sse("step_started", {"label": lbl, "tool": tool_name}, lead_index)
                    elif "Dossier" not in started_labels:
                        started_labels.add("Dossier")
                        yield _sse(
                            "step_started",
                            {"label": "Dossier", "tool": f"{settings.gemini_model}, structured"},
                            lead_index,
                        )

                elif node_name == "research_tools":
                    for st in update.get("tool_steps") or []:
                        step_record = {"step_index": step_idx, **st}
                        step_idx += 1
                        collected_steps.append(step_record)
                        ev_type = "step_failed" if st.get("status") == "failed" else "step_completed"
                        yield _sse(ev_type, step_record, lead_index)

                    # Immediately advance UI to Tech Audit once initial scrape succeeds
                    ran_tools = {s.get("tool") for s in collected_steps}
                    fetch_failed = any(
                        s.get("tool") == "fetch_company_website" and s.get("status") == "failed"
                        for s in collected_steps
                    )
                    if (
                        "fetch_company_website" in ran_tools
                        and not fetch_failed
                        and "Tech Audit" not in started_labels
                    ):
                        started_labels.add("Tech Audit")
                        yield _sse(
                            "step_started",
                            {"label": "Tech Audit", "tool": "detect_tech_and_signals"},
                            lead_index,
                        )

                    # If Phase 1 completed all core tools and skips extra research_agent round, start Dossier immediately
                    if (
                        {"fetch_company_website", "detect_tech_and_signals", "search_recent_company_news"}.issubset(ran_tools)
                        or fetch_failed
                    ) and "Dossier" not in started_labels:
                        started_labels.add("Dossier")
                        yield _sse(
                            "step_started",
                            {"label": "Dossier", "tool": f"{settings.gemini_model}, structured"},
                            lead_index,
                        )

                elif node_name == "dossier_agent":
                    dossier = update.get("dossier")
                    if dossier:
                        update_lead_dossier(lead_id, dossier)
                        yield _sse("dossier_ready", {"lead_id": lead_id, "dossier": dossier}, lead_index)
                    for st in update.get("tool_steps") or []:
                        step_record = {"step_index": step_idx, **st}
                        step_idx += 1
                        collected_steps.append(step_record)
                        yield _sse("step_completed", step_record, lead_index)
                    if "ICP Scoring" not in started_labels:
                        started_labels.add("ICP Scoring")
                        yield _sse(
                            "step_started",
                            {"label": "ICP Scoring", "tool": f"{settings.gemini_model}, structured"},
                            lead_index,
                        )

                elif node_name == "scoring_agent":
                    score = update.get("score")
                    if score:
                        update_lead_score(lead_id, score)
                        yield _sse("score_ready", {"lead_id": lead_id, "score": score}, lead_index)
                    for st in update.get("tool_steps") or []:
                        step_record = {"step_index": step_idx, **st}
                        step_idx += 1
                        collected_steps.append(step_record)
                        yield _sse("step_completed", step_record, lead_index)
                    if "Copywriting" not in started_labels:
                        started_labels.add("Copywriting")
                        yield _sse(
                            "step_started",
                            {"label": "Copywriting", "tool": f"{settings.gemini_model}, structured"},
                            lead_index,
                        )

                elif node_name == "outreach_agent":
                    outreach = update.get("outreach")
                    if outreach:
                        drafts = create_drafts_for_lead(lead_id, outreach)
                        yield _sse("drafts_ready", {"lead_id": lead_id, "drafts": drafts}, lead_index)
                    for st in update.get("tool_steps") or []:
                        step_record = {"step_index": step_idx, **st}
                        step_idx += 1
                        collected_steps.append(step_record)
                        yield _sse("step_completed", step_record, lead_index)

        total_ms = int((time.time() - started_at) * 1000)
        finish_run(run_id, "completed", total_ms, steps=collected_steps)
        yield _sse("run_completed", {"lead_id": lead_id, "run_id": run_id, "total_latency_ms": total_ms}, lead_index)

    except Exception as exc:
        total_ms = int((time.time() - started_at) * 1000)
        finish_run(run_id, "failed", total_ms, error=str(exc), steps=collected_steps)
        yield _sse("run_failed", {"lead_id": lead_id, "run_id": run_id, "error": str(exc)}, lead_index)
