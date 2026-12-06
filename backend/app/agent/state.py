import operator
from typing import Annotated, Any, Dict, List, Optional, TypedDict
from langchain_core.messages import BaseMessage


class AgentState(TypedDict):
    """Shared state passed across LangGraph agent nodes."""

    url: str
    icp_offer: str
    icp_industries: str
    icp_notes: str
    sender_name: str
    lead_id: str
    run_id: str

    # Phase 1: Research tool-calling loop
    messages: Annotated[List[BaseMessage], operator.add]
    round_count: int
    tool_steps: Annotated[List[Dict[str, Any]], operator.add]
    tool_findings: Annotated[List[Dict[str, Any]], operator.add]

    # Phase 2 & 3: Structured agent outputs
    dossier: Optional[Dict[str, Any]]
    score: Optional[Dict[str, Any]]
    outreach: Optional[Dict[str, Any]]
    error: Optional[str]
