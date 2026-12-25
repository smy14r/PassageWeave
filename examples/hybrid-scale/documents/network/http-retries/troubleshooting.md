# HTTP retry budgets: troubleshooting

This is fictional engineering documentation for retrieval testing, not an operational instruction for a deployed system.

## Evidence contract

### Detailed behavior

A response timeout does not prove that the server rejected the request. It may have committed the order before the client stopped waiting. Reuse a stable idempotency key across attempts and retrieve the recorded outcome rather than creating a fresh operation.

## Related reading

Compare this troubleshooting with the [companion page](decision.md); the companion addresses a different question and is not interchangeable evidence.
