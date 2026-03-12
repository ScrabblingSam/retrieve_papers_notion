"""Crossref literature search backend."""

from __future__ import annotations

from datetime import date

from ..config import Settings
from ..errors import BackendError
from ..models import PaperRecord
from ..utils import strip_markup


class CrossrefBackend:
    """Crossref works search implementation."""

    source_name = "crossref"

    def __init__(self, http_client: object, settings: Settings) -> None:
        self.http_client = http_client
        self.settings = settings

    def search(
        self,
        query: str,
        date_from: date | None,
        date_to: date | None,
        max_results: int,
    ) -> list[PaperRecord]:
        """Search Crossref and normalize the results."""

        filters = []
        if date_from:
            filters.append(f"from-pub-date:{date_from.isoformat()}")
        if date_to:
            filters.append(f"until-pub-date:{date_to.isoformat()}")

        params = {
            "query.bibliographic": query,
            "rows": max_results,
            "select": "DOI,title,author,abstract,container-title,published,published-print,published-online,URL",
        }
        if filters:
            params["filter"] = ",".join(filters)
        if self.settings.crossref_mailto:
            params["mailto"] = self.settings.crossref_mailto

        try:
            payload = self.http_client.get_json("https://api.crossref.org/works", params=params)
        except Exception as exc:
            raise BackendError("Crossref search failed.", details={"query": query, "reason": str(exc)}) from exc

        items = payload.get("message", {}).get("items", [])
        results: list[PaperRecord] = []
        for item in items:
            authors = []
            for author in item.get("author", []):
                given = author.get("given")
                family = author.get("family")
                if given and family:
                    authors.append(f"{given} {family}")
                elif family:
                    authors.append(family)
                elif given:
                    authors.append(given)
            journal_list = item.get("container-title") or []
            publication_date = self._extract_date(item)
            results.append(
                PaperRecord(
                    title=(item.get("title") or ["Untitled Crossref record"])[0],
                    authors=authors,
                    summary=strip_markup(item.get("abstract")),
                    journal=journal_list[0] if journal_list else None,
                    publication_date=publication_date,
                    doi=item.get("DOI"),
                    identifier=item.get("DOI"),
                    url=item.get("URL") or f"https://doi.org/{item['DOI']}",
                    source=self.source_name,
                    rank_hints={},
                )
            )
        return results

    @staticmethod
    def _extract_date(item: dict[str, object]) -> str | None:
        for key in ("published-print", "published-online", "published"):
            date_parts = item.get(key, {}).get("date-parts", []) if isinstance(item.get(key), dict) else []
            if date_parts and date_parts[0]:
                parts = [str(part) for part in date_parts[0]]
                while len(parts) < 3:
                    parts.append("1")
                return f"{int(parts[0]):04d}-{int(parts[1]):02d}-{int(parts[2]):02d}"
        return None
