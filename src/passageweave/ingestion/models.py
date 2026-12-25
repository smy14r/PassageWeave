from dataclasses import dataclass, field
from pathlib import Path

from markdown_it import MarkdownIt

def extract_title(content: str, fallback: str) -> str:
    tokens = MarkdownIt("commonmark").parse(content)
    for index, token in enumerate(tokens):
        if token.type == "heading_open" and token.tag == "h1" and token.level == 0:
            title = tokens[index + 1].content.strip()
            if title:
                return title
    return fallback


@dataclass(frozen=True)
class Document:
    path: Path
    content: str
    source_root: Path | None = field(default=None, kw_only=True, repr=False, compare=False)

    @property
    def title(self) -> str:
        return extract_title(self.content, self.path.stem)

    @property
    def source(self) -> str:
        if self.source_root is None:
            return self.path.name
        return self.path.relative_to(self.source_root).as_posix()

    @property
    def extension(self) -> str:
        return self.path.suffix

    def __str__(self) -> str:
        return f"Document(path={self.path}, content={self.content[:30]}...)"

    def __repr__(self) -> str:
        return f"Document(path={self.path!r}, content={self.content[:30]!r}...)"


