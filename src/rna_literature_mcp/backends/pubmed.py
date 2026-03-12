"""PubMed literature search backend."""

from __future__ import annotations

import logging
import xml.etree.ElementTree as ET
from datetime import date

from ..config import Settings
from ..errors import BackendError
from ..models import PaperRecord
from ..utils import normalize_whitespace, text_from_itertext

LOGGER = logging.getLogger(__name__)


MONTH_MAP = {
    "Jan": "01",
    "Feb": "02",
    "Mar": "03",
    "Apr": "04",
    "May": "05",
    "Jun": "06",
    "Jul": "07",
    "Aug": "08",
    "Sep": "09",
    "Oct": "10",
    "Nov": "11",
    "Dec": "12",
}


class PubMedBackend:
    """PubMed search implementation using NCBI E-utilities."""

    source_name = "pubmed"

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
        """Search PubMed and normalize the results."""

        term = self._build_term(query, date_from, date_to)
        search_params = {
            "db": "pubmed",
            "retmode": "json",
            "retmax": max_results,
            "sort": "pub_date",
            "term": term,
        }
        if self.settings.ncbi_api_key:
            search_params["api_key"] = self.settings.ncbi_api_key
        if self.settings.ncbi_email:
            search_params["email"] = self.settings.ncbi_email
            search_params["tool"] = "rna-literature-mcp"

        try:
            search_payload = self.http_client.get_json(
                "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esearch.fcgi",
                params=search_params,
            )
        except Exception as exc:
            raise BackendError("PubMed search failed.", details={"query": query, "reason": str(exc)}) from exc

        pmids = search_payload.get("esearchresult", {}).get("idlist", [])
        if not pmids:
            return []

        fetch_params = {
            "db": "pubmed",
            "retmode": "xml",
            "id": ",".join(pmids),
        }
        if self.settings.ncbi_api_key:
            fetch_params["api_key"] = self.settings.ncbi_api_key
        if self.settings.ncbi_email:
            fetch_params["email"] = self.settings.ncbi_email
            fetch_params["tool"] = "rna-literature-mcp"

        try:
            xml_payload = self.http_client.get_text(
                "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/efetch.fcgi",
                params=fetch_params,
            )
            root = ET.fromstring(xml_payload)
        except Exception as exc:
            raise BackendError(
                "PubMed detail fetch failed.",
                details={"pmids": pmids, "reason": str(exc)},
            ) from exc

        results: list[PaperRecord] = []
        for article in root.findall(".//PubmedArticle"):
            pmid = normalize_whitespace(article.findtext("./MedlineCitation/PMID"))
            title_node = article.find("./MedlineCitation/Article/ArticleTitle")
            title = text_from_itertext(title_node) or "Untitled PubMed record"
            abstract_parts = []
            for abstract_node in article.findall(".//Abstract/AbstractText"):
                label = abstract_node.attrib.get("Label")
                text = text_from_itertext(abstract_node)
                if text:
                    abstract_parts.append(f"{label}: {text}" if label else text)
            authors = []
            for author_node in article.findall(".//AuthorList/Author"):
                collective_name = normalize_whitespace(author_node.findtext("CollectiveName"))
                if collective_name:
                    authors.append(collective_name)
                    continue
                last_name = normalize_whitespace(author_node.findtext("LastName"))
                initials = normalize_whitespace(author_node.findtext("Initials"))
                if last_name and initials:
                    authors.append(f"{last_name} {initials}")
                elif last_name:
                    authors.append(last_name)
            journal = normalize_whitespace(article.findtext("./MedlineCitation/Article/Journal/Title"))
            pub_date = self._parse_pub_date(article)
            doi = None
            for article_id in article.findall(".//PubmedData/ArticleIdList/ArticleId"):
                if article_id.attrib.get("IdType") == "doi":
                    doi = normalize_whitespace(article_id.text)
                    break
            pmcid = None
            for article_id in article.findall(".//PubmedData/ArticleIdList/ArticleId"):
                if article_id.attrib.get("IdType") == "pmc":
                    pmcid = normalize_whitespace(article_id.text)
                    break
            results.append(
                PaperRecord(
                    title=title,
                    authors=authors,
                    summary=" ".join(abstract_parts) if abstract_parts else None,
                    journal=journal,
                    publication_date=pub_date,
                    doi=doi,
                    identifier=pmid,
                    url=f"https://pubmed.ncbi.nlm.nih.gov/{pmid}/" if pmid else "https://pubmed.ncbi.nlm.nih.gov/",
                    source=self.source_name,
                    rank_hints={"pmcid": pmcid},
                )
            )
        LOGGER.info("PubMed returned %s normalized records for query=%s", len(results), query)
        return results

    @staticmethod
    def _build_term(query: str, date_from: date | None, date_to: date | None) -> str:
        if not date_from and not date_to:
            return query
        lower = date_from.isoformat().replace("-", "/") if date_from else "1000/01/01"
        upper = date_to.isoformat().replace("-", "/") if date_to else "3000/12/31"
        return f"({query}) AND (\"{lower}\"[Date - Publication] : \"{upper}\"[Date - Publication])"

    @staticmethod
    def _parse_pub_date(article: ET.Element) -> str | None:
        date_node = article.find("./MedlineCitation/Article/Journal/JournalIssue/PubDate")
        if date_node is None:
            return None
        year = normalize_whitespace(date_node.findtext("Year"))
        month = normalize_whitespace(date_node.findtext("Month"))
        day = normalize_whitespace(date_node.findtext("Day"))
        medline_date = normalize_whitespace(date_node.findtext("MedlineDate"))
        if year and month and day:
            month = MONTH_MAP.get(month, month.zfill(2))
            return f"{year}-{month.zfill(2)}-{day.zfill(2)}"
        if year and month:
            month = MONTH_MAP.get(month, month.zfill(2))
            return f"{year}-{month.zfill(2)}-01"
        if year:
            return f"{year}-01-01"
        if medline_date:
            return medline_date[:10]
        return None
