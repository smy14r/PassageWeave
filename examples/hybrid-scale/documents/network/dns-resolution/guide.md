# DNS caching and records: guide

This is fictional engineering documentation for retrieval testing, not an operational instruction for a deployed system.

## Evidence contract

1. Resolvers can keep the previous record until its cached TTL expires. Lower the TTL ahead of a planned transition, allowing the old cached lifetime to elapse before changing the endpoint. A DNS update is not an instantaneous global traffic switch.

## Related reading

Compare this guide with the [companion page](reference.md); the companion addresses a different question and is not interchangeable evidence.
