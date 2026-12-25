# CI artifact provenance: decision

This is fictional engineering documentation for retrieval testing, not an operational instruction for a deployed system.

## Evidence contract

```json
{
  "contract": "Keep untrusted build writes isolated from the cache trusted release jobs consume. Cache reuse is a performance optimization with a trust boundary. Use approved read-only or separately scoped caches rather than allowing arbitrary contributions to mutate release inputs."
}
```

## Related reading

Compare this decision with the [companion page](faq.MD); the companion addresses a different question and is not interchangeable evidence.
