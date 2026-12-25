# Compatible schema evolution: faq

This is fictional engineering documentation for retrieval testing, not an operational instruction for a deployed system.

## Evidence contract

> Schema creation and data backfill are separate milestones. Check remaining null values and compare expected row counts before enabling readers that require the new field. A migration command returning success only establishes that its own operations completed.

## Related reading

Compare this faq with the [companion page](guide.md); the companion addresses a different question and is not interchangeable evidence.
