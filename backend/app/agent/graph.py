from langgraph.graph import END, START, StateGraph
from app.agent.nodes.dossier_agent import dossier_agent_node
from app.agent.nodes.outreach_agent import outreach_agent_node
from app.agent.nodes.research_agent import make_research_nodes
from app.agent.nodes.scoring_agent import scoring_agent_node
from app.agent.state import AgentState
from app.agent.tools import make_research_tools
from app.agent.tools.cache import RunHtmlCache


def build_lead_graph():
    """Compile a fresh LangGraph StateGraph with an isolated per-run HTML cache."""
    cache = RunHtmlCache()
    tools = make_research_tools(cache)
    (
        research_agent_node,
        research_tools_node,
        should_continue_research,
        should_continue_after_tools,
    ) = make_research_nodes(tools)

    workflow = StateGraph(AgentState)

    workflow.add_node("research_agent", research_agent_node)
    workflow.add_node("research_tools", research_tools_node)
    workflow.add_node("dossier_agent", dossier_agent_node)
    workflow.add_node("scoring_agent", scoring_agent_node)
    workflow.add_node("outreach_agent", outreach_agent_node)

    # Phase 1: Dynamic tool-calling loop with early exit once core tools finish
    workflow.add_edge(START, "research_agent")
    workflow.add_conditional_edges(
        "research_agent",
        should_continue_research,
        {
            "research_tools": "research_tools",
            "dossier_agent": "dossier_agent",
        },
    )
    workflow.add_conditional_edges(
        "research_tools",
        should_continue_after_tools,
        {
            "research_agent": "research_agent",
            "dossier_agent": "dossier_agent",
        },
    )

    # Phase 2 -> Phase 3 sequential structured pipeline
    workflow.add_edge("dossier_agent", "scoring_agent")
    workflow.add_edge("scoring_agent", "outreach_agent")
    workflow.add_edge("outreach_agent", END)

    return workflow.compile()
