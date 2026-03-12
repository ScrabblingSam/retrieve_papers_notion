# Codex Cloud Task

Use this when creating the cloud task in `chatgpt.com/codex`.

## Command

```bash
python3 scripts/cloud_sync_literature_to_notion.py
```

## Prompt

```text
Run python3 scripts/cloud_sync_literature_to_notion.py in this repository. Use the configured environment variables. Search recent RNA therapeutics, suppressor tRNA design, nonsense suppression, RNA 3D structure prediction, engineered RNA, and related bioinformatics papers, then update the configured Notion page with a dated section. For each new paper, include Date, URL, and Abstract. Do not append duplicate URLs that are already present on the page.
```

## Required environment variables

- `NOTION_API_TOKEN`
- `NOTION_TARGET_PAGE`
- `NCBI_EMAIL`

## Optional environment variables

- `RNA_LITERATURE_QUERY`
- `RNA_LITERATURE_SOURCES`
- `RNA_LITERATURE_DATE_FROM`
- `RNA_LITERATURE_DATE_TO`
- `RNA_LITERATURE_MAX_RESULTS`

## Internet domains

- `api.notion.com`
- `eutils.ncbi.nlm.nih.gov`
- `api.crossref.org`
- `export.arxiv.org`

## Notes

- The Notion integration behind `NOTION_API_TOKEN` must have access to the target page.
- This cloud task does not depend on the local `rna-literature` MCP server or the local Codex desktop automation runtime.
