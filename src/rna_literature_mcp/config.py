"""Environment-driven configuration."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from .utils import read_dotenv


PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_STATE_DIR = Path.home() / ".rna-literature-mcp"
DEFAULT_DB_PATH = DEFAULT_STATE_DIR / "experimental_results.sqlite"
DEFAULT_DOWNLOAD_DIR = DEFAULT_STATE_DIR / "downloads"


@dataclass(slots=True)
class Settings:
    """Runtime settings for the MCP server."""

    project_root: Path
    db_path: Path
    download_dir: Path
    log_level: str
    http_timeout_seconds: float
    max_results_default: int
    default_sources: list[str]
    download_pdfs: bool
    ncbi_email: str | None
    ncbi_api_key: str | None
    unpaywall_email: str | None
    crossref_mailto: str | None

    @classmethod
    def from_env(cls) -> "Settings":
        """Load settings from the process environment and local .env file."""

        env_from_file = read_dotenv(PROJECT_ROOT / ".env")
        merged = {**env_from_file, **os.environ}

        default_sources_raw = merged.get("RNA_LITERATURE_MCP_DEFAULT_SOURCES", "pubmed")
        default_sources = [item.strip().lower() for item in default_sources_raw.split(",") if item.strip()]

        return cls(
            project_root=PROJECT_ROOT,
            db_path=Path(merged.get("RNA_LITERATURE_MCP_DB_PATH", str(DEFAULT_DB_PATH))).expanduser(),
            download_dir=Path(
                merged.get("RNA_LITERATURE_MCP_DOWNLOAD_DIR", str(DEFAULT_DOWNLOAD_DIR))
            ).expanduser(),
            log_level=merged.get("RNA_LITERATURE_MCP_LOG_LEVEL", "INFO"),
            http_timeout_seconds=float(merged.get("RNA_LITERATURE_MCP_HTTP_TIMEOUT_SECONDS", "20")),
            max_results_default=int(merged.get("RNA_LITERATURE_MCP_MAX_RESULTS_DEFAULT", "10")),
            default_sources=default_sources or ["pubmed"],
            download_pdfs=merged.get("RNA_LITERATURE_MCP_DOWNLOAD_PDFS", "true").lower() == "true",
            ncbi_email=merged.get("NCBI_EMAIL"),
            ncbi_api_key=merged.get("NCBI_API_KEY"),
            unpaywall_email=merged.get("UNPAYWALL_EMAIL"),
            crossref_mailto=merged.get("CROSSREF_MAILTO"),
        )

    @property
    def user_agent(self) -> str:
        """Return a consistent user agent for HTTP calls."""

        contact = self.ncbi_email or self.crossref_mailto or "contact-not-configured"
        return f"rna-literature-mcp/0.1.0 ({contact})"
