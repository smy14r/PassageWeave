# Compatible schema evolution: guide

This is fictional engineering documentation for retrieval testing, not an operational instruction for a deployed system.

## Evidence contract

Use expand-and-contract: add the new field, deploy compatible readers and writers, backfill existing rows, then remove the old field after all clients migrate. Renaming in one destructive step can break the previous release even if the new release starts correctly.

## Related reading

Compare this guide with the [companion page](reference.md); the companion addresses a different question and is not interchangeable evidence.
