from dataclasses import dataclass, field
from typing import Dict


@dataclass
class CachedPage:
    url: str
    html: str
    headers: Dict[str, str]


@dataclass
class RunHtmlCache:
    """Run-scoped cache holding raw HTML & headers so raw HTML is never sent to the LLM."""
    pages: Dict[str, CachedPage] = field(default_factory=dict)

    def store(self, ref_id: str, url: str, html: str, headers: Dict[str, str]) -> str:
        self.pages[ref_id] = CachedPage(url=url, html=html, headers=headers)
        return ref_id

    def get(self, ref_id: str) -> CachedPage | None:
        return self.pages.get(ref_id)
