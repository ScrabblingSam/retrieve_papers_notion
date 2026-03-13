"""A tiny HTTP client wrapper around the Python standard library."""

from __future__ import annotations

import json
from typing import Any
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from .config import Settings


class HttpClient:
    """Small wrapper so backends stay easy to test."""

    def __init__(self, settings: Settings) -> None:
        self._timeout = settings.http_timeout_seconds
        self._headers = {"User-Agent": settings.user_agent}

    def get_json(
        self,
        url: str,
        params: dict[str, Any] | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        payload = self.get_text(url, params=params, headers=headers)
        return json.loads(payload)

    def get_text(
        self,
        url: str,
        params: dict[str, Any] | None = None,
        headers: dict[str, str] | None = None,
    ) -> str:
        return self._request("GET", url, params=params, headers=headers).decode("utf-8")

    def get_bytes(
        self,
        url: str,
        params: dict[str, Any] | None = None,
        headers: dict[str, str] | None = None,
    ) -> bytes:
        return self._request("GET", url, params=params, headers=headers)

    def request_json(
        self,
        method: str,
        url: str,
        body: dict[str, Any] | list[Any] | None = None,
        params: dict[str, Any] | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """Send a JSON request and decode the JSON response."""

        payload = json.dumps(body).encode("utf-8") if body is not None else None
        merged_headers = {"Content-Type": "application/json", **(headers or {})}
        response = self._request(method, url, params=params, headers=merged_headers, body=payload)
        return json.loads(response.decode("utf-8"))

    def close(self) -> None:
        """Compatibility no-op for interface symmetry."""

    def _request(
        self,
        method: str,
        url: str,
        params: dict[str, Any] | None = None,
        headers: dict[str, str] | None = None,
        body: bytes | None = None,
    ) -> bytes:
        final_url = url
        if params:
            query_string = urlencode(params, doseq=True)
            separator = "&" if "?" in url else "?"
            final_url = f"{url}{separator}{query_string}"
        request = Request(final_url, headers={**self._headers, **(headers or {})}, data=body, method=method)
        with urlopen(request, timeout=self._timeout) as response:
            return response.read()
