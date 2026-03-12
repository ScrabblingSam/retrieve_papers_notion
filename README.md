# RNA Literature MCP Server

`rna-literature-mcp` is a local stdio MCP server for research workflows around RNA therapeutics, suppressor tRNA design, nonsense suppression, RNA structure, and related bioinformatics topics.

It exposes three tools:

- `search_papers`
- `retrieve_paper_pdf`
- `query_experimental_database`

The implementation is intentionally small and inspectable. I chose a minimal in-repo stdio MCP implementation instead of a framework-heavy SDK so the server stays offline-friendly, has a very small dependency set, and keeps the research logic separate from protocol handling. If you later want the official Python MCP SDK, the service layer is already isolated enough to swap transports without rewriting the retrieval code.

## Project structure

```text
rna-literature-mcp/
├── .env.example
├── README.md
├── example_config/
│   ├── AGENTS.md
│   └── config.toml
├── pyproject.toml
├── scripts/
│   └── init_db.py
├── skills/
│   └── literature-monitor/
│       └── SKILL.md
├── src/
│   └── rna_literature_mcp/
│       ├── backends/
│       ├── config.py
│       ├── database.py
│       ├── errors.py
│       ├── http_client.py
│       ├── identifier.py
│       ├── logging_utils.py
│       ├── models.py
│       ├── repositories.py
│       ├── schemas.py
│       ├── server.py
│       ├── services/
│       └── utils.py
└── tests/
```

## Architecture

- `backends/`: Source-specific adapters for PubMed, Crossref, and arXiv.
- `services/`: Research-facing logic for paper search, PDF resolution, and database queries.
- `repositories.py`: Database abstraction with a concrete SQLite backend and a clean seam for a later PostgreSQL implementation.
- `server.py`: A thin MCP transport and tool-dispatch layer. It only validates inputs, calls services, and formats structured tool results.
- `database.py`: Schema creation plus synthetic seed data for local workflow testing.

Runtime defaults:

- Local mutable state is stored outside the checkout at `~/.rna-literature-mcp/` by default.
- Keep `NOTION_API_TOKEN`, `NOTION_TARGET_PAGE`, and any real experimental database paths in environment variables only, not in tracked files.

## Tool behavior

### `search_papers`

Purpose: Search recent literature with a bias toward PubMed and high-signal journals.

Inputs:

- `query` (string, required)
- `date_from` (ISO date, optional)
- `date_to` (ISO date, optional)
- `max_results` (int, optional, default `10`, max `50`)
- `sources` (list of `pubmed`, `crossref`, `arxiv`; optional, default `["pubmed"]`)

Output fields:

- `date`
- `title`
- `authors`
- `abstract`
- `summary`
- `journal`
- `publication_date`
- `doi`
- `identifier`
- `url`
- `source`
- `rank_hints`

Notes:

- Results are merged across backends and ranked with a simple deterministic policy.
- PubMed is prioritized by default.
- Journals containing `nature`, `science`, or `cell` receive a ranking boost.
- Crossref and arXiv are optional sources when broader recall is more important than strict curation.
- `date` and `abstract` are convenience aliases for downstream automations that want a simpler paper schema.

### `retrieve_paper_pdf`

Purpose: Resolve a DOI, PMID, PMCID, arXiv ID, or direct URL to the best legal/open full-text path available.

Resolution order:

1. Direct arXiv PDF
2. PubMed Central OA lookup via NCBI
3. Unpaywall OA lookup when `UNPAYWALL_EMAIL` is configured
4. Best available landing page via Crossref, PubMed, or the original URL

Output fields:

- `input_identifier`
- `resolved_identifier`
- `pdf_url`
- `local_saved_path`
- `open_access`
- `fallback_landing_page_url`
- `status`
- `reason`
- `warnings`

Notes:

- The server never fabricates PDF availability.
- Uncertain identifier resolution is surfaced explicitly in `resolved_identifier.notes`.
- If a PDF URL is found and `RNA_LITERATURE_MCP_DOWNLOAD_PDFS=true`, the server downloads it to `~/.rna-literature-mcp/downloads/` by default.

### `query_experimental_database`

Purpose: Search local assay and design records relevant to nonsense suppression or RNA design work.

Inputs:

- `query` (string, required; use `*` for a filter-only query)
- `filters` (JSON object, optional)
- `max_results` (int, optional, default `10`, max `100`)

Supported filters:

- `target_gene`
- `transcript`
- `mutation`
- `stop_codon`
- `assay_type`
- `cell_line`
- `system`
- `source_paper_doi`
- `source_paper_pmid`
- `min_readthrough_efficiency`
- `max_readthrough_efficiency`

Output:

- `records`
- `provenance`
- `warnings`

The bundled database is seeded with synthetic example records so you can test the workflow safely before connecting lab data.

## Setup

```bash
cd /path/to/rna-literature-mcp
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -e .
cp .env.example .env
python scripts/init_db.py --force
```

## Running the server locally

Directly from the checkout:

```bash
cd /path/to/rna-literature-mcp
export PYTHONPATH=/path/to/rna-literature-mcp/src
python3 -m rna_literature_mcp.server
```

Installed entrypoint:

```bash
cd /path/to/rna-literature-mcp
source .venv/bin/activate
rna-literature-mcp
```

## Cloud-compatible literature task

The local automation you created is tied to the Codex desktop app and a local worktree. For background execution when the app is closed, use a cloud task that runs this repo directly and does not depend on the local `rna-literature` MCP server.

This repository now includes [`cloud_sync_literature_to_notion.py`](scripts/cloud_sync_literature_to_notion.py), which:

- queries PubMed and optional Crossref/arXiv directly through their APIs
- deduplicates against URLs already present on the target Notion page
- appends a dated Notion section with `Date`, `URL`, and `Abstract`

Required environment variables for the cloud task:

- `NOTION_API_TOKEN`
- `NOTION_TARGET_PAGE`
- `NCBI_EMAIL`
- `UNPAYWALL_EMAIL` if you later extend the cloud flow to use OA PDF resolution

The Notion integration for `NOTION_API_TOKEN` must be granted access to the target page.
Keep the target page URL or page ID only in `NOTION_TARGET_PAGE` inside the cloud task environment. Do not hardcode it into this repository.
The cloud-sync script omits the resolved Notion page ID from stdout so task logs do not expose it by default.

Optional environment variables:

- `RNA_LITERATURE_QUERY`
- `RNA_LITERATURE_SOURCES`
- `RNA_LITERATURE_DATE_FROM`
- `RNA_LITERATURE_DATE_TO`
- `RNA_LITERATURE_MAX_RESULTS`

Run it locally or in a cloud container:

```bash
cd /path/to/rna-literature-mcp
PYTHONPATH=src python3 scripts/cloud_sync_literature_to_notion.py
```

To run this as a Codex cloud task:

1. Push this repository to GitHub.
2. Open [chatgpt.com/codex](https://chatgpt.com/codex) and connect the repository.
3. Create a cloud task in that repo, and set the environment variables above in the Codex cloud environment.
4. Enable agent internet access for the domains you actually need, at minimum:
   - `api.notion.com`
   - `eutils.ncbi.nlm.nih.gov`
   - `api.crossref.org` if using Crossref
   - `export.arxiv.org` if using arXiv
5. Use a prompt such as:

```text
Run python3 scripts/cloud_sync_literature_to_notion.py in this repository. Use the configured environment variables. Update the target Notion page with a dated section listing each new paper's Date, URL, and Abstract. Do not add duplicate URLs already present on the page.
```

A ready-to-paste task spec is included at [`example_config/codex-cloud-task.md`](example_config/codex-cloud-task.md).

## Tests and smoke test

Run unit tests:

```bash
cd /path/to/rna-literature-mcp
PYTHONPATH=src python3 -m unittest discover -s tests -v
```

Run a local smoke test that exercises the MCP dispatcher with stubbed paper/PDF backends and the real SQLite seed database:

```bash
cd /path/to/rna-literature-mcp
PYTHONPATH=src python3 -m rna_literature_mcp.server --smoke-test
```

## Codex integration

An example config is included at [`example_config/config.toml`](example_config/config.toml).

Example Codex CLI registration:

```bash
codex mcp add rna-literature \
  --env PYTHONPATH=/path/to/rna-literature-mcp/src \
  --env RNA_LITERATURE_MCP_DB_PATH=~/.rna-literature-mcp/experimental_results.sqlite \
  --env NCBI_EMAIL=your.email@example.org \
  --env UNPAYWALL_EMAIL=your.email@example.org \
  -- python3 -m rna_literature_mcp.server
```

An example AGENTS snippet is included at [`example_config/AGENTS.md`](example_config/AGENTS.md).

## Notion workflow

If you also have the Notion MCP connected, the recommended flow is:

1. Use `search_papers` to collect recent papers.
2. Optionally use `retrieve_paper_pdf` for deeper review.
3. Update the target Notion page with a dated section or table containing `Date`, `URL`, and `Abstract`.
4. Skip URLs already present on the page unless you intentionally want duplicates or refreshed notes.

## Troubleshooting

- `ModuleNotFoundError: rna_literature_mcp`: Set `PYTHONPATH=/path/to/project/src` or install with `pip install -e .`.
- Empty PubMed results: Confirm your query is meaningful for PubMed syntax and that your date range is not overly restrictive.
- PDFs are not downloading: Check `UNPAYWALL_EMAIL`, `NCBI_EMAIL`, and whether the paper is actually open access.
- SQLite errors: Rebuild the bundled database with `python scripts/init_db.py --force`.
- Codex does not see the tools: Recheck the MCP registration, then restart Codex.

## Limitations

- PubMed abstracts depend on what NCBI returns for the selected PMID set.
- Crossref metadata is useful for recall but often has weaker abstracts and author normalization than PubMed.
- arXiv search is intentionally simple and best used as an optional supplement, not as the primary search source.
- The bundled database contains synthetic workflow examples, not validated lab results.
- PostgreSQL is not implemented yet; the repository abstraction is in place so a `PostgresExperimentalRepository` can be added later without changing the tool surface.

## Recommended next improvements

1. Add Europe PMC as a literature backend and OA resolver.
2. Add a PostgreSQL repository implementation.
3. Add result caching for repeated PubMed/Crossref/arXiv calls.
4. Add richer query-expansion helpers for domain-specific synonyms and gene/PTC patterns.
5. Add optional full-text extraction for OA PDFs after retrieval.

## Example automation prompt

Use this prompt for a weekly Codex automation:

```text
Find new papers related to RNA therapeutics or suppressor tRNA design, summarize important findings, cross-reference our experimental database, and write a concise research note.
```

If you want the automation to update Notion as well, use a prompt like:

```text
Find new papers related to RNA therapeutics, suppressor tRNA design, nonsense suppression, RNA 3D structure prediction, engineered RNAs, and related bioinformatics topics. Use the local literature MCP server to collect recent papers, then update the target Notion page with a dated section that lists each paper's Date, URL, and Abstract. Skip URLs already present on the page.
```

For Codex Cloud, prefer the repository script instead of the local MCP server:

```text
Run python3 scripts/cloud_sync_literature_to_notion.py in this repository using the configured NOTION and literature environment variables. Search recent RNA therapeutics and suppressor tRNA papers, then append only new URLs to the target Notion page with Date, URL, and Abstract.
```
