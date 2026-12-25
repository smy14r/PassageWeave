"""Compatibility exports for the original document module."""

from passageweave.ingestion.loader import extract_title, load_document, load_markdown_files
from passageweave.ingestion.models import Document


__all__ = ["Document", "extract_title", "load_document", "load_markdown_files"]
