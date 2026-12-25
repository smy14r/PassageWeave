# DocPilot Architecture

DocPilot discovers Markdown files, loads UTF-8 content, and preserves source
metadata in typed document records.

The parser produces Markdown blocks with heading paths and source line ranges.
The chunker groups related blocks into searchable passages.
