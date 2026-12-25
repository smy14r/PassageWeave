# Time-zone scheduling: troubleshooting

This is fictional engineering documentation for retrieval testing, not an operational instruction for a deployed system.

## Evidence contract

### Detailed behavior

The scheduled wall-clock time can occur twice during a daylight-saving overlap. Define whether the scheduler runs on the first occurrence, the second, or once using a durable schedule identity. Do not let ambiguous local timestamps silently create duplicate work.

## Related reading

Compare this troubleshooting with the [companion page](decision.md); the companion addresses a different question and is not interchangeable evidence.
