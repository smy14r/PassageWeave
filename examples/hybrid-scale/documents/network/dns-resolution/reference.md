---
fixture: synthetic
owner: example-team
---

# DNS caching and records: reference

This is fictional engineering documentation for retrieval testing, not an operational instruction for a deployed system.

## Evidence contract

**Review note:** The fictional `negative_ttl_seconds` bounds how long a resolver caches a not-found answer, set to 60 seconds here. Creating the missing name does not necessarily clear that cached negative answer immediately. Positive record TTL and negative caching are different settings. See the [companion reference](troubleshooting.md).

## Related reading

Compare this reference with the [companion page](troubleshooting.md); the companion addresses a different question and is not interchangeable evidence.
