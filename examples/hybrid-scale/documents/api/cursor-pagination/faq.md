# Cursor pagination contracts: faq

This is fictional engineering documentation for retrieval testing, not an operational instruction for a deployed system.

## Evidence contract

> A continuation cursor establishes an ordering boundary, not necessarily a snapshot of the collection at the first request. Concurrent updates may still affect visibility. A repeatable historical view requires an explicit snapshot or version contract in addition to keyset traversal.

## Related reading

Compare this faq with the [companion page](guide.md); the companion addresses a different question and is not interchangeable evidence.
