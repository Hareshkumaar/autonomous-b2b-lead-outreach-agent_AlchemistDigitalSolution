import json
import time
from concurrent.futures import ThreadPoolExecutor
from typing import Any, Literal
from langchain_core.messages import HumanMessage, SystemMessage, ToolMessage
from app.agent.llm import get_llm, invoke_with_retry
from app.agent.prompts import RESEARCH_SYSTEM_PROMPT
from app.agent.state import AgentState

MAX_ROUNDS = 4
CORE_TOOLS = {"fetch_company_website", "detect_tech_and_signals", "search_recent_company_news"}

STEP_LABEL_BY_TOOL = {
    "fetch_company_website": "Scraping",
    "detect_tech_and_signals": "Tech Audit",
    "search_recent_company_news": "News Lookup",
}


def _compact_output(data: Any) -> Any:
    """Keep step trace outputs readable without multi-kilobyte raw page dumps."""
    if not isinstance(data, dict):
        return data
    out = dict(data)
    if isinstance(out.get("main_text"), str) and len(out["main_text"]) > 400:
        out["main_text"] = out["main_text"][:400] + "..."
    if isinstance(out.get("subpages"), list):
        out["subpages"] = [{"url": s.get("url"), "title": s.get("title")} for s in out["subpages"]]
    return out


def make_research_nodes(tools: list):
    """Build Phase 1 LangGraph nodes with concurrent tool execution and smart early exit."""
    tool_map = {t.name: t for t in tools}

    def research_agent_node(state: AgentState) -> dict:
        llm = get_llm(temperature=0.1).bind_tools(tools)
        messages = list(state.get("messages") or [])
        if not messages:
            messages = [
                SystemMessage(content=RESEARCH_SYSTEM_PROMPT),
                HumanMessage(content=f"Research this target company URL: {state['url']}"),
            ]
            new_msgs = messages
        else:
            new_msgs = []

        ai_msg = invoke_with_retry(lambda: llm.invoke(messages))
        return {
            "messages": new_msgs + [ai_msg],
            "round_count": (state.get("round_count") or 0) + 1,
        }

    def _run_one_call(call: dict) -> tuple[ToolMessage, dict, dict]:
        name = call["name"]
        args = call.get("args") or {}
        started = time.time()
        status = "completed"
        try:
            fn = tool_map.get(name)
            if not fn:
                result = {"ok": False, "error": f"Unknown tool: {name}"}
                status = "failed"
            else:
                result = fn.invoke(args)
                if isinstance(result, dict) and result.get("ok") is False:
                    status = "failed"
        except Exception as exc:
            result = {"ok": False, "error": str(exc)}
            status = "failed"

        latency_ms = int((time.time() - started) * 1000)
        tool_msg = ToolMessage(
            content=json.dumps(result, ensure_ascii=False),
            tool_call_id=call["id"],
            name=name,
        )
        step = {
            "label": STEP_LABEL_BY_TOOL.get(name, name),
            "tool": name,
            "args": args,
            "output": _compact_output(result),
            "latency_ms": latency_ms,
            "status": status,
        }
        finding = {"tool": name, "args": args, "result": result}
        return tool_msg, step, finding

    def research_tools_node(state: AgentState) -> dict:
        last_msg = state["messages"][-1]
        tool_calls = getattr(last_msg, "tool_calls", None) or []
        if len(tool_calls) <= 1:
            results = [_run_one_call(c) for c in tool_calls]
        else:
            with ThreadPoolExecutor(max_workers=min(3, len(tool_calls))) as pool:
                results = list(pool.map(_run_one_call, tool_calls))

        return {
            "messages": [r[0] for r in results],
            "tool_steps": [r[1] for r in results],
            "tool_findings": [r[2] for r in results],
        }

    def should_continue_research(state: AgentState) -> Literal["research_tools", "dossier_agent"]:
        if (state.get("round_count") or 0) >= MAX_ROUNDS:
            return "dossier_agent"
        last_msg = state["messages"][-1]
        if getattr(last_msg, "tool_calls", None):
            return "research_tools"
        return "dossier_agent"

    def should_continue_after_tools(state: AgentState) -> Literal["research_agent", "dossier_agent"]:
        """Skip extra LLM summary round once all core tools ran or initial fetch failed."""
        findings = state.get("tool_findings") or []
        ran_tools = {f.get("tool") for f in findings}
        if CORE_TOOLS.issubset(ran_tools):
            return "dossier_agent"
        for f in findings:
            if f.get("tool") == "fetch_company_website":
                res = f.get("result") or {}
                if res.get("ok") is False:
                    return "dossier_agent"
        if (state.get("round_count") or 0) >= MAX_ROUNDS:
            return "dossier_agent"
        return "research_agent"

    return research_agent_node, research_tools_node, should_continue_research, should_continue_after_tools
