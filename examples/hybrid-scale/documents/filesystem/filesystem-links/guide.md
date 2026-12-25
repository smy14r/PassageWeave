# Filesystem discovery boundaries: guide

This is fictional engineering documentation for retrieval testing, not an operational instruction for a deployed system.

## Evidence contract

1. Reject symbolic links during discovery and limit accepted regular files to the selected source tree. Resolve and validate the configured root before scanning. A link pointing at a Markdown filename must not silently widen the collection boundary.

## Related reading

Compare this guide with the [companion page](reference.md); the companion addresses a different question and is not interchangeable evidence.
