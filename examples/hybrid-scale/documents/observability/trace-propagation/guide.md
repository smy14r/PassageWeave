# Distributed trace context: guide

This is fictional engineering documentation for retrieval testing, not an operational instruction for a deployed system.

## Evidence contract

1. Propagate the trace context through supported HTTP headers and message metadata, then create child spans for local work. Preserve the causal relationship across asynchronous handoff. Logging the same arbitrary string everywhere is not equivalent to a structured trace hierarchy.

## Related reading

Compare this guide with the [companion page](reference.md); the companion addresses a different question and is not interchangeable evidence.
