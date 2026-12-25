# Cursor pagination contracts: guide

This is fictional engineering documentation for retrieval testing, not an operational instruction for a deployed system.

## Evidence contract

Use a cursor containing the last stable ordered key and fetch records after that key. Include a unique tie-breaker when the primary sort field is not unique. Offset paging can shift records between pages when concurrent insertions change row positions.

## Related reading

Compare this guide with the [companion page](reference.md); the companion addresses a different question and is not interchangeable evidence.
