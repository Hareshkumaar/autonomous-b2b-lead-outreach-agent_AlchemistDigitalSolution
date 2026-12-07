import json
import time
from langchain_core.messages import HumanMessage, SystemMessage
from pydantic import ValidationError
from app.agent.llm import invoke_llm
from app.agent.prompts import SCORING_SYSTEM_PROMPT
from app.agent.state import AgentState
from app.config import settings
from app.schemas.icp import IcpScore


def _normalize_score(raw: IcpScore) -> dict:
    """Enforce exact rubric bounds, arithmetic sum, and Hot/Warm/Cold label in code."""
    data = raw.model_dump()
    bd = data["breakdown"]

    bd["industry_fit"]["max"] = 35
    bd["industry_fit"]["score"] = max(0, min(35, int(bd["industry_fit"]["score"])))

    bd["tech_gap_opportunity"]["max"] = 35
    bd["tech_gap_opportunity"]["score"] = max(0, min(35, int(bd["tech_gap_opportunity"]["score"])))

    bd["growth_signals"]["max"] = 30
    bd["growth_signals"]["score"] = max(0, min(30, int(bd["growth_signals"]["score"])))

    total = bd["industry_fit"]["score"] + bd["tech_gap_opportunity"]["score"] + bd["growth_signals"]["score"]
    total = max(1, min(100, total))

    data["fit_score"] = total
    data["fit_label"] = "hot" if total >= 70 else "warm" if total >= 40 else "cold"
    return data


def scoring_agent_node(state: AgentState) -> dict:
    """Phase 2B: Evaluate CompanyDossier against user's ICP and generate 3 evidence-backed pain points."""
    started = time.time()
    dossier = state.get("dossier") or {}

    icp_block = (
        f"User Offer: {state['icp_offer']}\n"
        f"Target Industries: {state.get('icp_industries') or 'Not specified'}\n"
        f"Extra ICP Notes: {state.get('icp_notes') or 'None'}"
    )
    base_prompt = f"{icp_block}\n\nCompany Dossier JSON:\n{json.dumps(dossier, ensure_ascii=False)}"

    last_err = ""
    score_obj: IcpScore | None = None
    for attempt in range(2):
        prompt = base_prompt if attempt == 0 else f"{base_prompt}\n\nFix validation error:\n{last_err}"
        try:
            res = invoke_llm(
                0.1,
                lambda llm, p=prompt: llm.with_structured_output(IcpScore).invoke(
                    [SystemMessage(content=SCORING_SYSTEM_PROMPT), HumanMessage(content=p)]
                ),
            )
            score_obj = res if isinstance(res, IcpScore) else IcpScore.model_validate(res)
            break
        except ValidationError as exc:
            last_err = str(exc)

    if score_obj is None:
        raise ValueError(f"Failed to produce valid IcpScore: {last_err}")

    score = _normalize_score(score_obj)
    latency_ms = int((time.time() - started) * 1000)

    return {
        "score": score,
        "tool_steps": [
            {
                "label": "ICP Scoring",
                "tool": f"{settings.gemini_model}, structured",
                "args": {"offer": state["icp_offer"][:80]},
                "output": {
                    "fit_score": score["fit_score"],
                    "fit_label": score["fit_label"],
                    "industry_fit": score["breakdown"]["industry_fit"]["score"],
                    "tech_gap_opportunity": score["breakdown"]["tech_gap_opportunity"]["score"],
                    "growth_signals": score["breakdown"]["growth_signals"]["score"],
                },
                "latency_ms": latency_ms,
                "status": "completed",
            }
        ],
    }
