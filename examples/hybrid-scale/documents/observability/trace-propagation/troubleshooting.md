# Distributed trace context: troubleshooting

This is fictional engineering documentation for retrieval testing, not an operational instruction for a deployed system.

## Evidence contract

### Detailed behavior

The enqueue operation may omit trace metadata or the worker may fail to extract it. Inject context when publishing and extract it before starting the consumer span. For batched unrelated messages, represent separate causes with links rather than inventing a single parent.

## Related reading

Compare this troubleshooting with the [companion page](decision.md); the companion addresses a different question and is not interchangeable evidence.
