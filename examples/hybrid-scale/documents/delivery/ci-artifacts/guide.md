# CI artifact provenance: guide

This is fictional engineering documentation for retrieval testing, not an operational instruction for a deployed system.

## Evidence contract

Build once, test that artifact, and promote the same immutable artifact digest between environments. Rebuilding for deployment can introduce different dependencies or compiler output. Record the source revision and build inputs with the artifact to make provenance inspectable.

## Related reading

Compare this guide with the [companion page](reference.md); the companion addresses a different question and is not interchangeable evidence.
