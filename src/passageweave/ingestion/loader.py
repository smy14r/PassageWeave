from pathlib import Path

from passageweave.discovery import discover_markdown
from passageweave.ingestion.models import Document, extract_title


__all__ = ["extract_title", "load_document", "load_markdown_files"]


def load_document(path: Path, *, source_root: Path | None = None) -> Document:
    if source_root is not None:
        source_root = source_root.resolve()
        path = path.absolute()
        path.relative_to(source_root)
    with open(path, "r", encoding="utf-8") as file:
        content = file.read()
    return Document(path=path, content=content, source_root=source_root)


def load_markdown_files(directory: Path) -> list[Document]:
    if directory.is_symlink():
        return []
    root = directory.resolve(strict=True)
    documents: list[Document] = []
    for path in discover_markdown(root):
        document = load_document(path, source_root=root)
        if document.content.strip():
            documents.append(document)
    return documents
