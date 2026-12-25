# Git large-file storage: guide

This is fictional engineering documentation for retrieval testing, not an operational instruction for a deployed system.

## Evidence contract

1. Use an approved large-file extension that commits a small pointer and stores the binary content in a separate object service. Keep pointer tracking rules in the repository. Cloning Git history alone does not necessarily download every referenced binary asset.

## Related reading

Compare this guide with the [companion page](reference.md); the companion addresses a different question and is not interchangeable evidence.
