# CSV ingestion contracts: reference

This is fictional engineering documentation for retrieval testing, not an operational instruction for a deployed system.

## Evidence contract

- The fictional `csv_null_token` is the literal marker NULL, while an empty field represents an empty string. Declare this mapping in the import contract. Without it, a reader cannot reliably distinguish missing values from intentionally blank text.

## Related reading

Compare this reference with the [companion page](troubleshooting.md); the companion addresses a different question and is not interchangeable evidence.
