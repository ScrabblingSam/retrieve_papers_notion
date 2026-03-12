"""Paper PDF and landing-page resolution service."""

from __future__ import annotations

import logging
import shutil
import xml.etree.ElementTree as ET
from pathlib import Path
from urllib.parse import quote

from ..config import Settings
from ..errors import BackendError, IdentifierResolutionError
from ..identifier import ResolvedIdentifier, resolve_identifier
from ..utils import normalize_whitespace, sanitize_filename

LOGGER = logging.getLogger(__name__)


class PaperRetrievalService:
    """Resolve identifiers into OA PDF paths or best-available landing pages."""

    def __init__(self, http_client: object, settings: Settings) -> None:
        self.http_client = http_client
        self.settings = settings

    def retrieve(self, identifier: str) -> dict[str, object]:
        """Resolve a paper identifier into PDF or landing-page metadata."""

        resolved = resolve_identifier(identifier)
        if resolved.kind == "unknown":
            raise IdentifierResolutionError(
                "Could not determine the identifier type.",
                details={"identifier": identifier, "notes": resolved.notes},
            )

        result = {
            "input_identifier": identifier,
            "resolved_identifier": resolved.to_dict(),
            "pdf_url": None,
            "local_saved_path": None,
            "open_access": False,
            "fallback_landing_page_url": None,
            "status": "metadata_only",
            "reason": None,
            "warnings": [],
        }

        if resolved.kind == "url":
            return self._handle_direct_url(result, resolved)
        if resolved.kind == "arxiv":
            return self._handle_arxiv(result, resolved)

        ncbi_metadata = self._lookup_ncbi_identifiers(resolved)
        result["resolved_identifier"] = {
            **result["resolved_identifier"],
            "notes": result["resolved_identifier"]["notes"] + ncbi_metadata.get("notes", []),
        }

        pmcid = ncbi_metadata.get("pmcid")
        if pmcid:
            oa_pdf = self._lookup_pmc_pdf(pmcid)
            if oa_pdf:
                result["pdf_url"] = oa_pdf
                result["open_access"] = True
                result["fallback_landing_page_url"] = f"https://pmc.ncbi.nlm.nih.gov/articles/{pmcid}/"
                result["status"] = "pdf_available"

        doi = ncbi_metadata.get("doi") or (resolved.value if resolved.kind == "doi" else None)
        if not result["pdf_url"] and doi and self.settings.unpaywall_email:
            unpaywall = self._lookup_unpaywall(doi)
            if unpaywall.get("pdf_url"):
                result["pdf_url"] = unpaywall["pdf_url"]
                result["open_access"] = bool(unpaywall.get("open_access"))
                result["fallback_landing_page_url"] = unpaywall.get("landing_page_url")
                result["status"] = "pdf_available"
            elif unpaywall.get("landing_page_url"):
                result["fallback_landing_page_url"] = unpaywall["landing_page_url"]
                result["reason"] = "Unpaywall did not report an open-access PDF."

        if not result["fallback_landing_page_url"]:
            result["fallback_landing_page_url"] = self._best_landing_page(resolved, ncbi_metadata)

        if result["pdf_url"] and self.settings.download_pdfs:
            try:
                result["local_saved_path"] = str(self._download_pdf(result["pdf_url"], resolved))
            except BackendError as exc:
                LOGGER.warning("PDF download failed: %s", exc)
                result["warnings"].append(exc.message)

        if not result["pdf_url"] and not result["reason"]:
            result["reason"] = "No legal/open PDF path was found for this identifier."

        return result

    def _handle_direct_url(self, result: dict[str, object], resolved: ResolvedIdentifier) -> dict[str, object]:
        result["fallback_landing_page_url"] = resolved.value
        if resolved.value.lower().endswith(".pdf"):
            result["pdf_url"] = resolved.value
            result["status"] = "pdf_available"
            result["warnings"].append("Open-access status was not verified for the direct PDF URL.")
            if self.settings.download_pdfs:
                try:
                    result["local_saved_path"] = str(self._download_pdf(resolved.value, resolved))
                except BackendError as exc:
                    result["warnings"].append(exc.message)
        else:
            result["reason"] = "Direct URL does not look like a PDF; returning landing page metadata."
        return result

    def _handle_arxiv(self, result: dict[str, object], resolved: ResolvedIdentifier) -> dict[str, object]:
        result["pdf_url"] = f"https://arxiv.org/pdf/{resolved.value}.pdf"
        result["fallback_landing_page_url"] = f"https://arxiv.org/abs/{resolved.value}"
        result["open_access"] = True
        result["status"] = "pdf_available"
        if self.settings.download_pdfs:
            try:
                result["local_saved_path"] = str(self._download_pdf(result["pdf_url"], resolved))
            except BackendError as exc:
                result["warnings"].append(exc.message)
        return result

    def _lookup_ncbi_identifiers(self, resolved: ResolvedIdentifier) -> dict[str, object]:
        params = {
            "ids": resolved.value,
            "format": "json",
            "versions": "no",
        }
        if self.settings.ncbi_email:
            params["email"] = self.settings.ncbi_email
            params["tool"] = "rna-literature-mcp"
        try:
            payload = self.http_client.get_json(
                "https://www.ncbi.nlm.nih.gov/pmc/utils/idconv/v1.0/",
                params=params,
            )
        except Exception as exc:
            raise BackendError(
                "NCBI identifier conversion failed.",
                details={"identifier": resolved.value, "reason": str(exc)},
            ) from exc

        records = payload.get("records", [])
        if not records:
            return {"notes": ["NCBI could not map the identifier to PMID/PMCID/DOI metadata."]}
        record = records[0]
        notes = []
        if "errmsg" in record:
            notes.append(str(record["errmsg"]))
        return {
            "pmid": record.get("pmid"),
            "pmcid": record.get("pmcid"),
            "doi": record.get("doi"),
            "notes": notes,
        }

    def _lookup_pmc_pdf(self, pmcid: str) -> str | None:
        params = {"id": pmcid}
        try:
            payload = self.http_client.get_text(
                "https://www.ncbi.nlm.nih.gov/pmc/utils/oa/oa.fcgi",
                params=params,
            )
            root = ET.fromstring(payload)
        except Exception as exc:
            raise BackendError(
                "PMC open-access lookup failed.",
                details={"pmcid": pmcid, "reason": str(exc)},
            ) from exc

        record = root.find(".//record")
        if record is None:
            return None
        for link in record.findall(".//link"):
            if link.attrib.get("format") == "pdf":
                href = link.attrib.get("href")
                if not href:
                    continue
                return href.replace("ftp://", "https://")
        return None

    def _lookup_unpaywall(self, doi: str) -> dict[str, object]:
        try:
            payload = self.http_client.get_json(
                f"https://api.unpaywall.org/v2/{quote(doi, safe='')}",
                params={"email": self.settings.unpaywall_email},
            )
        except Exception as exc:
            raise BackendError(
                "Unpaywall lookup failed.",
                details={"doi": doi, "reason": str(exc)},
            ) from exc
        best_location = payload.get("best_oa_location") or {}
        return {
            "open_access": payload.get("is_oa", False),
            "pdf_url": best_location.get("url_for_pdf"),
            "landing_page_url": best_location.get("url"),
        }

    @staticmethod
    def _best_landing_page(resolved: ResolvedIdentifier, ncbi_metadata: dict[str, object]) -> str | None:
        if ncbi_metadata.get("pmcid"):
            return f"https://pmc.ncbi.nlm.nih.gov/articles/{ncbi_metadata['pmcid']}/"
        if ncbi_metadata.get("pmid"):
            return f"https://pubmed.ncbi.nlm.nih.gov/{ncbi_metadata['pmid']}/"
        if ncbi_metadata.get("doi"):
            return f"https://doi.org/{ncbi_metadata['doi']}"
        if resolved.kind == "doi":
            return f"https://doi.org/{resolved.value}"
        if resolved.kind == "pmid":
            return f"https://pubmed.ncbi.nlm.nih.gov/{resolved.value}/"
        if resolved.kind == "pmcid":
            return f"https://pmc.ncbi.nlm.nih.gov/articles/{resolved.value}/"
        return resolved.value if resolved.kind == "url" else None

    def _download_pdf(self, pdf_url: str, resolved: ResolvedIdentifier) -> Path:
        self.settings.download_dir.mkdir(parents=True, exist_ok=True)
        suffix = ".pdf"
        destination = self.settings.download_dir / f"{sanitize_filename(resolved.value)}{suffix}"
        temp_destination = destination.with_suffix(".tmp")

        try:
            content = self.http_client.get_bytes(pdf_url)
        except Exception as exc:
            raise BackendError(
                "PDF download failed.",
                details={"pdf_url": pdf_url, "reason": str(exc)},
            ) from exc

        temp_destination.write_bytes(content)
        shutil.move(temp_destination, destination)
        return destination
