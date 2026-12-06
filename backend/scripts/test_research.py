"""CLI test script: python -m scripts.test_research https://example.com"""
import json
import sys
from app.agent.graph import build_lead_graph


def main():
    url = sys.argv[1] if len(sys.argv) > 1 else "https://example.com"
    offer = sys.argv[2] if len(sys.argv) > 2 else "AI automation and custom web development for e-commerce and SaaS brands."
    graph = build_lead_graph()
    result = graph.invoke(
        {
            "url": url,
            "icp_offer": offer,
            "icp_industries": "E-commerce, SaaS",
            "icp_notes": "",
            "sender_name": "Sam",
            "lead_id": "cli-test",
            "run_id": "cli-run",
            "messages": [],
            "round_count": 0,
            "tool_steps": [],
            "tool_findings": [],
            "dossier": None,
            "score": None,
            "outreach": None,
            "error": None,
        }
    )
    print("=== STEPS ===")
    print(json.dumps(result.get("tool_steps"), indent=2))
    print("=== DOSSIER ===")
    print(json.dumps(result.get("dossier"), indent=2))
    print("=== SCORE ===")
    print(json.dumps(result.get("score"), indent=2))
    print("=== OUTREACH ===")
    print(json.dumps(result.get("outreach"), indent=2))


if __name__ == "__main__":
    main()
