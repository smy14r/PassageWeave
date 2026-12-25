# Stream consumer offsets: guide

This is fictional engineering documentation for retrieval testing, not an operational instruction for a deployed system.

## Evidence contract

Commit the consumer offset after the durable side effect succeeds. A crash before the commit can replay the record, so processing must tolerate duplicates. Committing before the effect risks losing work because restart begins after a record that was never fully processed.

## Related reading

Compare this guide with the [companion page](reference.md); the companion addresses a different question and is not interchangeable evidence.
