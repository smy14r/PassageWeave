# Redis cache behavior: reference

This is fictional engineering documentation for retrieval testing, not an operational instruction for a deployed system.

## Evidence contract

- The fictional `cache_refresh_jitter_ms` spreads refresh scheduling over a 400-millisecond interval. Jitter reduces synchronized refresh bursts across keys; it does not extend the documented freshness bound. Per-key refresh coordination is still needed when many callers request one expired key.

## Related reading

Compare this reference with the [companion page](troubleshooting.md); the companion addresses a different question and is not interchangeable evidence.
