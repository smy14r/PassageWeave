# Redis cache behavior: faq

This is fictional engineering documentation for retrieval testing, not an operational instruction for a deployed system.

## Evidence contract

> A cached not-found result remains negative until it expires or is invalidated. Invalidate negative entries when a record is created, and use a short bounded negative TTL. Negative caching reduces repeated misses but must not be treated as permanent absence.

## Related reading

Compare this faq with the [companion page](guide.md); the companion addresses a different question and is not interchangeable evidence.
