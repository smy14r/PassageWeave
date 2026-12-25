# CSV ingestion contracts: guide

This is fictional engineering documentation for retrieval testing, not an operational instruction for a deployed system.

## Evidence contract

Use a CSV parser with an explicit delimiter and quoting contract instead of splitting each line on commas. Quoted fields may contain delimiters and newline characters. Preserve the parser's record boundaries rather than assuming one physical line always represents one record.

## Related reading

Compare this guide with the [companion page](reference.md); the companion addresses a different question and is not interchangeable evidence.
