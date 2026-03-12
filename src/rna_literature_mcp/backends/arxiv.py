"""arXiv literature search backend."""

from __future__ import annotations

import xml.etree.ElementTree as ET
from datetime import date

from ..errors import BackendError
from ..models import PaperRecord
from ..utils import normalize_whitespace


ATOM_NS = {"atom": "http://www.w3.org/2005/Atom", "arxiv": "http://arxiv.org/schemas/atom"}


class ArxivBackend:
    """arXiv Atom API search implementation."""

    source_name = "arxiv"

    def __init__(self, http_client: object) -> None:
        self.http_client = http_client

    def search(
        self,
        query: str,
        date_from: date | None,
        date_to: date | None,
        max_results: int,
    ) -> list[PaperRecord]:
        """Search arXiv and normalize the results."""

        params = {
            "search_query": f"all:{query}",
            "sortBy": "submittedDate",
            "sortOrder": "descending",
            "start": 0,
            "max_results": max_results,
        }
        try:
            payload = self.http_client.get_text("https://export.arxiv.org/api/query", params=params)
            root = ET.fromstring(payload)
        except Exception as exc:
            raise BackendError("arXiv search failed.", details={"query": query, "reason": str(exc)}) from exc

        results: list[PaperRecord] = []
        for entry in root.findall("atom:entry", ATOM_NS):
            published = normalize_whitespace(entry.findtext("atom:published", namespaces=ATOM_NS))
            publication_date = published[:10] if published else None
            if date_from and publication_date and publication_date < date_from.isoformat():
                continue
            if date_to and publication_date and publication_date > date_to.isoformat():
                continue
            landing_url = normalize_whitespace(entry.findtext("atom:id", namespaces=ATOM_NS))
            arxiv_id = landing_url.rstrip("/").split("/")[-1] if landing_url else None
            pdf_url = None
            for link in entry.findall("atom:link", ATOM_NS):
                if link.attrib.get("title") == "pdf" or link.attrib.get("type") == "application/pdf":
                    pdf_url = link.attrib.get("href")
                    break
            results.append(
                PaperRecord(
                    title=normalize_whitespace(entry.findtext("atom:title", namespaces=ATOM_NS))
                    or "Untitled arXiv record",
                    authors=[
                        normalize_whitespace(author.findtext("atom:name", namespaces=ATOM_NS)) or "Unknown author"
                        for author in entry.findall("atom:author", ATOM_NS)
                    ],
                    summary=normalize_whitespace(entry.findtext("atom:summary", namespaces=ATOM_NS)),
                    journal="arXiv",
                    publication_date=publication_date,
                    doi=normalize_whitespace(entry.findtext("arxiv:doi", namespaces=ATOM_NS)),
                    identifier=arxiv_id,
                    url=landing_url or pdf_url or "https://arxiv.org/",
                    source=self.source_name,
                    rank_hints={"pdf_url": pdf_url},
                )
            )
        return results
