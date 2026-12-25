# Reproducible container builds: guide

This is fictional engineering documentation for retrieval testing, not an operational instruction for a deployed system.

## Evidence contract

1. Copy the dependency manifest and lockfile before copying frequently changing application source. Install dependencies in that earlier layer, then add source in a later layer. Cache reuse remains valid only when the dependency inputs and build contract have not changed.

## Related reading

Compare this guide with the [companion page](reference.md); the companion addresses a different question and is not interchangeable evidence.
