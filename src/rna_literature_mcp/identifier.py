"""Paper identifier parsing and normalization."""

from __future__ import annotations

import re
from dataclasses import dataclass, field


DOI_RE = re.compile(r"^(?:https?://(?:dx\.)?doi\.org/)?(10\.\d{4,9}/\S+)$", re.IGNORECASE)
PMID_RE = re.compile(r"^(?:PMID:?\s*)?(\d+)$", re.IGNORECASE)
PMCID_RE = re.compile(r"^(?:PMCID:?\s*)?(PMC\d+)$", re.IGNORECASE)
ARXIV_RE = re.compile(
    r"^(?:arXiv:)?((?:\d{4}\.\d{4,5})(?:v\d+)?|[a-z-]+(?:\.[A-Z]{2})?/\d{7}(?:v\d+)?)$",
    re.IGNORECASE,
)
URL_RE = re.compile(r"^https?://", re.IGNORECASE)


@dataclass(slots=True)
class ResolvedIdentifier:
    """Normalized identifier with resolution notes."""

    kind: str
    value: str
    confidence: str
    notes: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, object]:
        """Return a JSON-ready representation."""

        return {
            "kind": self.kind,
            "value": self.value,
            "confidence": self.confidence,
            "notes": self.notes,
        }


def resolve_identifier(raw_identifier: str) -> ResolvedIdentifier:
    """Classify a user-supplied paper identifier."""

    identifier = raw_identifier.strip()
    doi_match = DOI_RE.match(identifier)
    if doi_match:
        return ResolvedIdentifier(kind="doi", value=doi_match.group(1), confidence="high")

    pmcid_match = PMCID_RE.match(identifier)
    if pmcid_match:
        return ResolvedIdentifier(kind="pmcid", value=pmcid_match.group(1).upper(), confidence="high")

    pmid_match = PMID_RE.match(identifier)
    if pmid_match:
        return ResolvedIdentifier(kind="pmid", value=pmid_match.group(1), confidence="high")

    arxiv_match = ARXIV_RE.match(identifier)
    if arxiv_match:
        return ResolvedIdentifier(kind="arxiv", value=arxiv_match.group(1), confidence="medium")

    if URL_RE.match(identifier):
        notes = []
        if identifier.lower().endswith(".pdf"):
            notes.append("Direct URL appears to point to a PDF.")
        else:
            notes.append("Direct URL will be treated as a landing page unless a PDF path is discovered.")
        return ResolvedIdentifier(kind="url", value=identifier, confidence="high", notes=notes)

    return ResolvedIdentifier(
        kind="unknown",
        value=identifier,
        confidence="low",
        notes=["Identifier format was not recognized unambiguously."],
    )
