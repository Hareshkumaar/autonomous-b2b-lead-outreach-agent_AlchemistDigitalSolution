import csv
import io
from typing import Any


def build_lead_csv(lead: dict[str, Any], drafts: list[dict[str, Any]]) -> str:
    """Build CRM-ready CSV export for an approved lead campaign."""
    by_ch = {d["channel"]: d for d in drafts}
    cold = by_ch.get("cold_email", {})
    followup = by_ch.get("followup_email", {})
    note = by_ch.get("linkedin_note", {})
    dm = by_ch.get("linkedin_dm", {})

    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(
        [
            "company",
            "url",
            "fit_score",
            "pitch_angle",
            "cold_subject",
            "cold_body",
            "followup_subject",
            "followup_body",
            "linkedin_note",
            "linkedin_dm",
            "status",
        ]
    )
    writer.writerow(
        [
            lead.get("company_name") or "",
            lead.get("url") or "",
            lead.get("fit_score") or 0,
            lead.get("pitch_angle") or "",
            cold.get("subject") or "",
            cold.get("body") or "",
            followup.get("subject") or "",
            followup.get("body") or "",
            note.get("body") or "",
            dm.get("body") or "",
            "approved",
        ]
    )
    return buf.getvalue()
