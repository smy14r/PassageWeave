# Ingestion API Reference

`load_markdown_files(directory: Path)` returns nonempty Markdown documents.
Each record exposes its title, relative source path, content, and extension.

`load_document(path: Path, source_root=...)` loads one file, including empty
content, for incremental indexing.
