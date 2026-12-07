import json
import time
from langchain_core.messages import HumanMessage, SystemMessage
from pydantic import ValidationError
from app.agent.llm import invoke_llm
from app.agent.prompts import DOSSIER_SYSTEM_PROMPT
from app.agent.state import AgentState
from app.config import settings
from app.schemas.dossier import CompanyDossier


def dossier_agent_node(state: AgentState) -> dict:
    """Phase 2A: Synthesize research tool findings into a Pydantic-validated CompanyDossier."""
    started = time.time()
    findings = state.get("tool_findings") or []

    base_prompt = (
        f"Target URL: {state['url']}\n\n"
        f"Research Tool Findings JSON:\n{json.dumps(findings, ensure_ascii=False)}"
    )

    last_err = ""
    dossier_obj: CompanyDossier | None = None
    for attempt in range(2):
        prompt = base_prompt if attempt == 0 else f"{base_prompt}\n\nPrevious schema validation error:\n{last_err}"
        try:
            res = invoke_llm(
                0.1,
                lambda llm, p=prompt: llm.with_structured_output(CompanyDossier).invoke(
                    [SystemMessage(content=DOSSIER_SYSTEM_PROMPT), HumanMessage(content=p)]
                ),
            )
            dossier_obj = res if isinstance(res, CompanyDossier) else CompanyDossier.model_validate(res)
            break
        except ValidationError as exc:
            last_err = str(exc)

    if dossier_obj is None:
        raise ValueError(f"Failed to produce valid CompanyDossier: {last_err}")

    dossier = dossier_obj.model_dump()
    latency_ms = int((time.time() - started) * 1000)

    return {
        "dossier": dossier,
        "tool_steps": [
            {
                "label": "Dossier",
                "tool": f"{settings.gemini_model}, structured",
                "args": {"url": state["url"]},
                "output": {
                    "company_name": dossier["company_name"],
                    "data_quality": dossier["data_quality"],
                    "offerings": dossier["offerings"][:5],
                },
                "latency_ms": latency_ms,
                "status": "completed",
            }
        ],
    }
