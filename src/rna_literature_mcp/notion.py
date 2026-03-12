"""Notion API helpers for cloud-compatible literature sync."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any

from .errors import BackendError, ValidationError


NOTION_VERSION = "2026-03-11"
PAGE_ID_RE = re.compile(
    r"([0-9a-fA-F]{32}|[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12})"
)


def normalize_notion_page_id(raw_value: str) -> str:
    """Extract and normalize a Notion page ID from a raw ID or page URL."""

    match = PAGE_ID_RE.search(raw_value)
    if match is None:
        raise ValidationError(
            "Could not parse a Notion page ID from NOTION_TARGET_PAGE.",
            details={"provided": bool(raw_value)},
        )
    value = match.group(1).replace("-", "")
    return f"{value[0:8]}-{value[8:12]}-{value[12:16]}-{value[16:20]}-{value[20:32]}"


@dataclass(slots=True)
class NotionPaper:
    """Simple paper shape for Notion export."""

    title: str
    url: str
    date: str | None
    abstract: str | None
    journal: str | None
    doi: str | None


class NotionClient:
    """Very small Notion API client for appending paper summaries to a page."""

    def __init__(self, http_client: object, token: str) -> None:
        self.http_client = http_client
        self.headers = {
            "Authorization": f"Bearer {token}",
            "Notion-Version": NOTION_VERSION,
        }

    def collect_page_urls(self, page_id: str) -> set[str]:
        """Collect URL strings already present in a page."""

        urls: set[str] = set()
        self._collect_block_urls_recursive(page_id, urls)
        return urls

    def append_literature_section(
        self,
        page_id: str,
        section_title: str,
        papers: list[NotionPaper],
        query: str,
        sources: list[str],
        date_from: str | None,
        date_to: str | None,
    ) -> None:
        """Append a literature update section to a Notion page."""

        summary_parts = [f"Query: {query}", f"Sources: {', '.join(sources)}"]
        if date_from or date_to:
            summary_parts.append(f"Date window: {date_from or 'open'} to {date_to or 'open'}")
        else:
            summary_parts.append("Date window: default recent window")

        blocks: list[dict[str, Any]] = [
            self._heading_block(section_title),
            self._paragraph_block(" | ".join(summary_parts)),
        ]

        if not papers:
            blocks.append(self._paragraph_block("No new paper URLs were found after deduplicating against the page."))
        else:
            for paper in papers:
                blocks.extend(self._paper_blocks(paper))

        for chunk in _chunked(blocks, 100):
            self.http_client.request_json(
                "PATCH",
                f"https://api.notion.com/v1/blocks/{page_id}/children",
                body={"children": chunk},
                headers=self.headers,
            )

    def _collect_block_urls_recursive(self, block_id: str, urls: set[str]) -> None:
        cursor: str | None = None
        while True:
            params = {"page_size": 100}
            if cursor:
                params["start_cursor"] = cursor
            try:
                payload = self.http_client.get_json(
                    f"https://api.notion.com/v1/blocks/{block_id}/children",
                    params=params,
                    headers=self.headers,
                )
            except Exception as exc:
                raise BackendError(
                    "Failed to read the target Notion page.",
                    details={"reason": str(exc)},
                    retryable=False,
                ) from exc

            for block in payload.get("results", []):
                urls.update(_extract_urls_from_value(block))
                if block.get("has_children"):
                    self._collect_block_urls_recursive(block["id"], urls)

            if not payload.get("has_more"):
                return
            cursor = payload.get("next_cursor")

    @staticmethod
    def _heading_block(text: str) -> dict[str, Any]:
        return {
            "object": "block",
            "type": "heading_2",
            "heading_2": {"rich_text": [_text(text)]},
        }

    @staticmethod
    def _paragraph_block(text: str) -> dict[str, Any]:
        return {
            "object": "block",
            "type": "paragraph",
            "paragraph": {"rich_text": [_text(text)]},
        }

    @staticmethod
    def _paper_blocks(paper: NotionPaper) -> list[dict[str, Any]]:
        date_text = paper.date or "Unknown date"
        bullet_text = [_text(f"Date: {date_text} | URL: ")]
        bullet_text.append(_link_text(paper.url, paper.url))
        if paper.journal:
            bullet_text.append(_text(f" | Journal: {paper.journal}"))
        if paper.doi:
            bullet_text.append(_text(f" | DOI: {paper.doi}"))

        abstract = paper.abstract or "Abstract unavailable from the selected source."
        return [
            {
                "object": "block",
                "type": "bulleted_list_item",
                "bulleted_list_item": {"rich_text": bullet_text},
            },
            {
                "object": "block",
                "type": "paragraph",
                "paragraph": {
                    "rich_text": [
                        _text(f"Title: {paper.title}"),
                        _text(" | Abstract: "),
                        _text(abstract),
                    ]
                },
            },
        ]


def _text(text: str) -> dict[str, Any]:
    return {
        "type": "text",
        "text": {"content": text},
    }


def _link_text(text: str, url: str) -> dict[str, Any]:
    return {
        "type": "text",
        "text": {"content": text, "link": {"url": url}},
    }


def _extract_urls_from_value(value: Any) -> set[str]:
    urls: set[str] = set()
    if isinstance(value, dict):
        href = value.get("href")
        if isinstance(href, str) and href.startswith(("http://", "https://")):
            urls.add(href)
        text = value.get("text")
        if isinstance(text, dict):
            link = text.get("link")
            if isinstance(link, dict):
                url = link.get("url")
                if isinstance(url, str) and url.startswith(("http://", "https://")):
                    urls.add(url)
        for child in value.values():
            urls.update(_extract_urls_from_value(child))
    elif isinstance(value, list):
        for item in value:
            urls.update(_extract_urls_from_value(item))
    return urls


def _chunked(values: list[dict[str, Any]], size: int) -> list[list[dict[str, Any]]]:
    return [values[index : index + size] for index in range(0, len(values), size)]
