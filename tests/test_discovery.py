import unittest
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from passageweave.__main__ import main
from passageweave.discovery import discover_markdown
from passageweave.document import extract_title, load_document, load_markdown_files
from unittest.mock import patch

class TestDiscoverMarkdown(unittest.TestCase):
    def test_discover_markdown(self):
        with TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            (root / "file1.md").write_text("# File 1")
            (root / "file2.txt").write_text("File 2")
            (root / "subdir").mkdir()
            (root / "subdir" / "file3.md").write_text("# File 3")

            expected = sorted([root / "file1.md", root / "subdir" / "file3.md"])
            result = discover_markdown(root)
            self.assertEqual(result, expected)

    def test_sorting(self):
        with TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            (root / "b.md").write_text("# B")
            (root / "a.md").write_text("# A")

            expected = sorted([root / "b.md", root / "a.md"])

            with patch.object(
                Path,
                "iterdir",
                return_value=iter([root / "b.md", root / "a.md"])
            ):
                result = discover_markdown(root)
                self.assertEqual(result, expected)

    def test_accepts_uppercase_extension(self):
        with TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            markdown_file = root / "GUIDE.MD"
            markdown_file.write_text("# Guide", encoding="utf-8")

            result = discover_markdown(root)

            self.assertEqual(result, [markdown_file])

    def test_ignores_non_markdown_files(self):
        with TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            (root / "file1.txt").write_text("File 1")
            (root / "file2.doc").write_text("File 2")

            result = discover_markdown(root)

            self.assertEqual(result, [])

class TestDocumentLoading(unittest.TestCase):
    def test_collection_metadata_filtering_and_content_preservation(self):
        with TemporaryDirectory() as tmpdir:
            root = Path(tmpdir).resolve()
            guides = root / "guides"
            guides.mkdir()
            content = "# Installation\n\n```python\n    print('hello')\n```\n"
            path = guides / "install.MD"
            path.write_text(content, encoding="utf-8")
            (root / "fallback.md").write_text("No heading here.\n", encoding="utf-8")
            (root / "empty.md").write_text("", encoding="utf-8")
            (root / "whitespace.md").write_text(" \n\t", encoding="utf-8")
            (root / "config.json").write_text("{}", encoding="utf-8")
            (root / "notes.txt").write_text("Notes", encoding="utf-8")
            (root / "linked.md").symlink_to(path)

            documents = load_markdown_files(root)
            self.assertEqual([document.source for document in documents],
                             ["fallback.md", "guides/install.MD"])
            fallback, installed = documents
            self.assertEqual(fallback.title, "fallback")
            self.assertEqual(installed.title, "Installation")
            self.assertEqual(installed.extension, ".MD")
            self.assertEqual(installed.path, path)
            self.assertEqual(installed.content, content)
            self.assertEqual(load_document(root / "empty.md").content, "")

    def test_title_uses_first_real_h1_and_filename_fallback(self):
        cases = [
            ("## Section\n\n# First\n\n# Second\n", "First"),
            ("```markdown\n# Example\n```\n\n# Actual\n", "Actual"),
            ("~~~markdown\n# Example\n~~~\n\n# Actual\n", "Actual"),
            ("````markdown\n# Example\n```\n# Still code\n````\n# Actual\n", "Actual"),
            ("Title\n=====\n", "Title"),
            ("## Section\n\nNo H1.\n", "fallback"),
        ]
        for content, expected in cases:
            with self.subTest(content=content):
                self.assertEqual(extract_title(content, "fallback"), expected)

    def test_loading_errors_are_not_silently_skipped(self):
        with TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            path = root / "invalid.md"
            path.write_bytes(b"\xff")
            with self.assertRaises(UnicodeDecodeError):
                load_markdown_files(root)
            with self.assertRaises(ValueError):
                load_document(path, source_root=root / "other")
            with self.assertRaises(FileNotFoundError):
                load_markdown_files(root / "missing")

    def test_inspect_reports_metadata_and_nonempty_document_count(self):
        with TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            (root / "guide.md").write_text("# Guide\n\nInstructions.\n", encoding="utf-8")
            (root / "empty.md").write_text(" \n", encoding="utf-8")
            output = StringIO()
            with (
                patch("sys.argv", ["passageweave", "inspect", str(root), "--chunks"]),
                redirect_stdout(output),
            ):
                main()
            text = output.getvalue()
            self.assertIn("Title: Guide", text)
            self.assertIn("Source: guide.md", text)
            self.assertIn("Extension: .md", text)
            self.assertIn("Chunk: lines", text)
            self.assertIn("Loaded 1 Markdown documents.", text)
            self.assertNotIn("empty.md", text)


if __name__ == "__main__":
    unittest.main()