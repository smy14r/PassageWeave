from dataclasses import dataclass
from pathlib import Path

from markdown_it import MarkdownIt

from passageweave.ingestion.models import Document


@dataclass(frozen=True)
class MarkdownBlock:
    kind: str
    path: Path
    content: str
    start_line: int
    end_line: int
    heading_path: tuple[str, ...] = ()


def parse_document(document: Document) -> list[MarkdownBlock]:
    parser = MarkdownIt("commonmark").enable("table")
    source_lines = document.content.splitlines(keepends=True)
    blocks: list[MarkdownBlock] = []
    headings: list[tuple[int, str]] = []
    tokens = parser.parse(document.content)

    for index, token in enumerate(tokens):
        if token.level != 0 or token.nesting == -1 or token.map is None:
            continue

        if token.type == "heading_open":
            heading_level = int(token.tag[1:])
            heading_title = tokens[index + 1].content
            while headings and headings[-1][0] >= heading_level:
                headings.pop()
            headings.append((heading_level, heading_title))

        start, end = token.map
        blocks.append(
            MarkdownBlock(
                kind=token.type.removesuffix("_open"),
                path=document.path,
                content="".join(source_lines[start:end]),
                start_line=start + 1,
                end_line=end,
                heading_path=tuple(title for _, title in headings),
            )
        )

    return blocks