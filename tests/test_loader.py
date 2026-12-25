from pathlib import Path
import unittest

from passageweave.document import load_markdown_files as legacy_loader
from passageweave.ingestion.loader import load_markdown_files
from passageweave.ingestion.models import Document


class TestSampleDocuments(unittest.TestCase):
    def test_sample_collection_has_typed_metadata_and_excludes_unsupported_files(self):
        root = Path(__file__).resolve().parents[1] / "examples" / "sample-docs"
        documents = load_markdown_files(root)
        self.assertTrue(documents)
        self.assertEqual(
            {document.source for document in documents},
            {path.relative_to(root).as_posix() for path in root.glob("*.md")},
        )
        for document in documents:
            with self.subTest(source=document.source):
                self.assertIsInstance(document, Document)
                self.assertEqual(document.content,
                                 document.path.read_text(encoding="utf-8"))
                self.assertEqual(document.title,
                                 document.content.splitlines()[0].removeprefix("# "))
                self.assertEqual(document.extension, ".md")
        self.assertEqual(legacy_loader(root), documents)
