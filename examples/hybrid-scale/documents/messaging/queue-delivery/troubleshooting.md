# Queue delivery guarantees: troubleshooting

This is fictional engineering documentation for retrieval testing, not an operational instruction for a deployed system.

## Evidence contract

### Detailed behavior

A worker may commit its side effect and crash before acknowledging the message. The broker redelivers after the visibility lease expires because it cannot observe the application commit. Recover using the durable idempotency record rather than applying the side effect again.

## Related reading

Compare this troubleshooting with the [companion page](decision.md); the companion addresses a different question and is not interchangeable evidence.
