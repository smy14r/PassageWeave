from dataclasses import dataclass
from pathlib import Path

from passageweave.ingestion.models import Document
from passageweave.parsing import MarkdownBlock, parse_document


@dataclass(frozen=True)
class Chunk:
    path: Path
    content: str
    start_line: int
    end_line: int
    heading_path: tuple[str, ...] = ()
    oversized: bool = False


def chunk_document(document: Document, max_chars: int = 1500) -> list[Chunk]:
    if max_chars <= 0:
        raise ValueError("max_chars must be greater than zero")

    source_lines = document.content.splitlines(keepends=True)
    line_offsets = [0]
    for line in source_lines:
        line_offsets.append(line_offsets[-1] + len(line))

    groups: list[list[MarkdownBlock]] = []
    for block in parse_document(document):
        if (
            not groups
            or block.kind == "heading"
            or block.heading_path != groups[-1][0].heading_path
            or line_offsets[block.end_line]
            - line_offsets[groups[-1][0].start_line - 1] > max_chars
        ):
            groups.append([block])
        else:
            groups[-1].append(block)

    chunks: list[Chunk] = []
    for group in groups:
        start_line = group[0].start_line
        end_line = group[-1].end_line
        content = "".join(source_lines[start_line - 1:end_line])
        chunks.append(
            Chunk(
                path=document.path,
                content=content,
                start_line=start_line,
                end_line=end_line,
                heading_path=group[0].heading_path,
                oversized=len(content) > max_chars,
            )
        )
    return chunks