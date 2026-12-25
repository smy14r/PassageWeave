# Time-zone scheduling: guide

This is fictional engineering documentation for retrieval testing, not an operational instruction for a deployed system.

## Evidence contract

1. Store an unambiguous instant, commonly in UTC, along with the source zone when that context matters. Convert for display at the boundary. A local wall-clock value without an offset can identify two different instants during a daylight-saving transition.

## Related reading

Compare this guide with the [companion page](reference.md); the companion addresses a different question and is not interchangeable evidence.
