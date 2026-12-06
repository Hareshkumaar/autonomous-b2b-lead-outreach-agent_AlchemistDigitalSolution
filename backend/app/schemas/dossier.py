from typing import Literal, Optional
from pydantic import BaseModel, Field


class ContactsInfo(BaseModel):
    emails: list[str] = Field(default_factory=list)
    phones: list[str] = Field(default_factory=list)


class TechStackInfo(BaseModel):
    platform: Optional[str] = None
    frameworks: list[str] = Field(default_factory=list)
    analytics: list[str] = Field(default_factory=list)
    chat_widget: Optional[str] = None


class NewsSignal(BaseModel):
    title: str
    source: str = ""
    date: str = ""
    signal: Literal["hiring", "launch", "expansion", "funding", "other"] = "other"


class CompanyDossier(BaseModel):
    company_name: str
    url: str
    summary: str
    offerings: list[str] = Field(default_factory=list)
    value_propositions: list[str] = Field(default_factory=list)
    contacts: ContactsInfo = Field(default_factory=ContactsInfo)
    socials: list[str] = Field(default_factory=list)
    tech_stack: TechStackInfo = Field(default_factory=TechStackInfo)
    seo_gaps: list[str] = Field(default_factory=list)
    performance_notes: list[str] = Field(default_factory=list)
    news_signals: list[NewsSignal] = Field(default_factory=list)
    data_quality: Literal["full", "limited"] = "full"
    limitations: list[str] = Field(default_factory=list)
