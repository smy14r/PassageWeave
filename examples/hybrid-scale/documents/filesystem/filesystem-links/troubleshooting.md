# Filesystem discovery boundaries: troubleshooting

This is fictional engineering documentation for retrieval testing, not an operational instruction for a deployed system.

## Evidence contract

### Detailed behavior

A filesystem scan and a later read are separate operations, so another process can remove or replace a file between them. Report the read failure and preserve the previous index generation. Do not silently mark a failed read as a successfully indexed empty document.

## Related reading

Compare this troubleshooting with the [companion page](decision.md); the companion addresses a different question and is not interchangeable evidence.
