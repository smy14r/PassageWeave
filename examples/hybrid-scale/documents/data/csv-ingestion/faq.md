# CSV ingestion contracts: faq

This is fictional engineering documentation for retrieval testing, not an operational instruction for a deployed system.

## Evidence contract

> Parsing validates the file's record structure, not business types or required values. Validate headers, types, ranges, and row-level constraints before committing an import. Report rejected records with bounded diagnostics instead of counting every parsed row as successfully accepted.

## Related reading

Compare this faq with the [companion page](guide.md); the companion addresses a different question and is not interchangeable evidence.
