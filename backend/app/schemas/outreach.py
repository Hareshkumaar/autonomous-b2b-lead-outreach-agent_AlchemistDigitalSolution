from pydantic import BaseModel, Field


class EmailDraft(BaseModel):
    subject: str
    body: str


class LinkedInDrafts(BaseModel):
    connection_note: str
    dm: str


class OutreachCampaign(BaseModel):
    cold_email: EmailDraft
    followup_email: EmailDraft
    linkedin: LinkedInDrafts


class RegeneratedMessage(BaseModel):
    subject: str = ""
    body: str


class DraftPatchRequest(BaseModel):
    subject: str | None = None
    body: str = Field(..., min_length=1)


class RegenerateRequest(BaseModel):
    feedback: str = Field(..., min_length=2)


class ApproveRequest(BaseModel):
    lead_id: str
