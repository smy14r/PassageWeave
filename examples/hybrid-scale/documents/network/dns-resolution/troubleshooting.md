# DNS caching and records: troubleshooting

This is fictional engineering documentation for retrieval testing, not an operational instruction for a deployed system.

## Evidence contract

### Detailed behavior

The container may use a different resolver configuration and search domain from the host. Inspect its nameserver and search suffix configuration within the allowed runtime. A successful lookup on the host does not prove that the container sees the same DNS view.

## Related reading

Compare this troubleshooting with the [companion page](decision.md); the companion addresses a different question and is not interchangeable evidence.
