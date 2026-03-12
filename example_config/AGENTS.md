## Literature MCP

Use the `rna-literature` MCP server automatically when the task involves any of the following:

- searching for new papers on RNA therapeutics, suppressor tRNA design, nonsense suppression, RNA 3D structure prediction, engineered RNAs, or related bioinformatics topics
- retrieving a paper PDF or confirming whether an open-access full text is available from a DOI, PMID, PMCID, arXiv ID, or paper URL
- comparing literature findings against the local experimental database
- collecting literature results and writing them into a Notion page when the user provides a Notion destination

Preferred workflow:

1. Call `search_papers` first for discovery.
2. Call `retrieve_paper_pdf` for the most relevant DOI/PMID/PMCID/arXiv records when full text or open-access status matters.
3. Call `query_experimental_database` when the user asks for comparison with internal results, suppressor tRNA designs, assay outcomes, or PTC-specific observations.
4. If the user provides a Notion page, use the Notion MCP to append a dated literature section with `Date`, `URL`, and `Abstract` fields for each selected paper.

Do not fabricate metadata or PDF availability. If identifier resolution is uncertain, surface that uncertainty explicitly.
