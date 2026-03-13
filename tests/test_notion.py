"""Notion utility tests."""

from __future__ import annotations

import unittest

from rna_literature_mcp.notion import NotionClient, NotionPaper, normalize_notion_page_id


class NotionTests(unittest.TestCase):
    def test_normalize_notion_page_id_from_url(self) -> None:
        page_id = normalize_notion_page_id(
            "https://www.notion.so/example-workspace/example-page-0123456789abcdef0123456789abcdef?source=copy_link"
        )
        self.assertEqual(page_id, "01234567-89ab-cdef-0123-456789abcdef")

    def test_paper_blocks_include_date_url_and_abstract(self) -> None:
        blocks = NotionClient._paper_blocks(
            NotionPaper(
                title="Example paper",
                url="https://example.org/paper",
                date="2026-03-12",
                abstract="A concise abstract.",
                journal="Nature",
                doi="10.1000/example",
            )
        )
        bullet_text = blocks[0]["bulleted_list_item"]["rich_text"]
        paragraph_text = blocks[1]["paragraph"]["rich_text"]
        self.assertIn("Date: 2026-03-12", bullet_text[0]["text"]["content"])
        self.assertEqual(bullet_text[1]["text"]["link"]["url"], "https://example.org/paper")
        self.assertIn("Abstract", paragraph_text[0]["text"]["content"])


if __name__ == "__main__":
    unittest.main()
