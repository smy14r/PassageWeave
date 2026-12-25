# Container health probes: decision

This is fictional engineering documentation for retrieval testing, not an operational instruction for a deployed system.

## Evidence contract

```json
{
  "contract": "Use distinct checks when the actions differ: readiness withdraws traffic, while liveness restarts the container. Sharing a deep remote dependency check can cause unnecessary restarts. A common endpoint is acceptable only if its contract correctly separates these outcomes."
}
```

## Related reading

Compare this decision with the [companion page](faq.md); the companion addresses a different question and is not interchangeable evidence.
