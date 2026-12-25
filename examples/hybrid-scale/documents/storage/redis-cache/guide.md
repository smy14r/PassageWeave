# Redis cache behavior: guide

This is fictional engineering documentation for retrieval testing, not an operational instruction for a deployed system.

## Evidence contract

Invalidate the affected cache entry after the authoritative update commits, or replace it with the newly committed value. A time-to-live eventually removes old content but does not provide immediate freshness. Coordinate update ordering so a failed transaction does not publish an uncommitted value.

## Related reading

Compare this guide with the [companion page](reference.md); the companion addresses a different question and is not interchangeable evidence.
