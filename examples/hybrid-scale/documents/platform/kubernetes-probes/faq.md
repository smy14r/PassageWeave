# Container health probes: faq

This is fictional engineering documentation for retrieval testing, not an operational instruction for a deployed system.

## Evidence contract

> Readiness is a sampled admission signal, not a guarantee about every request. Capacity may change between probes and individual operations can fail. Preserve request-level error handling, deadlines, and monitoring even when all endpoints are ready.

## Related reading

Compare this faq with the [companion page](guide.md); the companion addresses a different question and is not interchangeable evidence.
