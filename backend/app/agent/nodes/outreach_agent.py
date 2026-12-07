import json
import time
from langchain_core.messages import HumanMessage, SystemMessage
from app.agent.llm import invoke_llm
from app.agent.prompts import OUTREACH_SYSTEM_PROMPT, REGENERATE_SYSTEM_PROMPT
from app.agent.state import AgentState
from app.config import settings
from app.schemas.outreach import OutreachCampaign, RegeneratedMessage
from app.utils.words import count_chars, count_words


def outreach_agent_node(state: AgentState) -> dict:
    """Phase 3: Draft 4 hyper-personalized outreach messages and enforce length rules."""
    started = time.time()
    dossier = state.get("dossier") or {}
    score = state.get("score") or {}
    sender = state.get("sender_name") or "Alex"

    base_prompt = (
        f"Sender Name: {sender}\n"
        f"User Offer: {state['icp_offer']}\n\n"
        f"ICP Score & Pain Points:\n{json.dumps(score, ensure_ascii=False)}\n\n"
        f"Company Dossier:\n{json.dumps(dossier, ensure_ascii=False)}"
    )

    campaign: OutreachCampaign | None = None
    violation = ""
    for attempt in range(2):
        prompt = base_prompt if attempt == 0 else f"{base_prompt}\n\nIMPORTANT FIX REQUIRED: {violation}"
        res = invoke_llm(
            0.4,
            lambda llm, p=prompt: llm.with_structured_output(OutreachCampaign).invoke(
                [SystemMessage(content=OUTREACH_SYSTEM_PROMPT), HumanMessage(content=p)]
            ),
        )
        candidate = res if isinstance(res, OutreachCampaign) else OutreachCampaign.model_validate(res)

        cold_words = count_words(candidate.cold_email.body)
        note_chars = count_chars(candidate.linkedin.connection_note)
        issues = []
        if cold_words >= 120:
            issues.append(f"cold_email.body has {cold_words} words; shorten strictly below 120 words.")
        if note_chars >= 200:
            issues.append(f"linkedin.connection_note has {note_chars} chars; shorten strictly below 200 chars.")

        campaign = candidate
        if not issues:
            break
        violation = " ".join(issues)

    outreach = campaign.model_dump()  # type: ignore[union-attr]
    latency_ms = int((time.time() - started) * 1000)

    return {
        "outreach": outreach,
        "tool_steps": [
            {
                "label": "Copywriting",
                "tool": f"{settings.gemini_model}, structured",
                "args": {"sender": sender},
                "output": {
                    "cold_email_words": count_words(outreach["cold_email"]["body"]),
                    "linkedin_note_chars": count_chars(outreach["linkedin"]["connection_note"]),
                    "channels": ["cold_email", "followup_email", "linkedin_note", "linkedin_dm"],
                },
                "latency_ms": latency_ms,
                "status": "completed",
            }
        ],
    }


def regenerate_single_draft(
    dossier: dict,
    score: dict,
    channel: str,
    current_subject: str,
    current_body: str,
    feedback: str,
    sender_name: str = "Alex",
) -> dict:
    """Rewrite a single HITL outreach draft using human feedback while keeping channel limits."""
    limit_note = ""
    if channel == "cold_email":
        limit_note = "Limit: body must be strictly under 120 words."
    elif channel == "linkedin_note":
        limit_note = "Limit: body must be strictly under 200 characters (subject empty)."
    elif channel == "linkedin_dm":
        limit_note = "Limit: concise conversational DM under 500 characters (subject empty)."

    prompt = (
        f"Channel: {channel}\n{limit_note}\n"
        f"Sender Name: {sender_name}\n"
        f"Reviewer Feedback: {feedback}\n\n"
        f"Current Subject: {current_subject}\nCurrent Body:\n{current_body}\n\n"
        f"Company Dossier:\n{json.dumps(dossier, ensure_ascii=False)}\n\n"
        f"ICP Score:\n{json.dumps(score, ensure_ascii=False)}"
    )

    msg: RegeneratedMessage | None = None
    for attempt in range(2):
        p = prompt if attempt == 0 else f"{prompt}\n\nMake sure you obey: {limit_note}"
        res = invoke_llm(
            0.4,
            lambda llm, txt=p: llm.with_structured_output(RegeneratedMessage).invoke(
                [SystemMessage(content=REGENERATE_SYSTEM_PROMPT), HumanMessage(content=txt)]
            ),
        )
        msg = res if isinstance(res, RegeneratedMessage) else RegeneratedMessage.model_validate(res)
        if channel == "cold_email" and count_words(msg.body) >= 120:
            continue
        if channel == "linkedin_note" and count_chars(msg.body) >= 200:
            continue
        break

    return msg.model_dump()  # type: ignore[union-attr]
