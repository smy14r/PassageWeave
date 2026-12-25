# Redis cache behavior: decision

This is fictional engineering documentation for retrieval testing, not an operational instruction for a deployed system.

## Evidence contract

```json
{
  "contract": "LRU eviction reclaims memory from less recently used entries when capacity is constrained. TTL expiration removes entries according to age and freshness requirements. These mechanisms solve different problems and can operate together; LRU does not guarantee fresh content."
}
```

## Related reading

Compare this decision with the [companion page](faq.md); the companion addresses a different question and is not interchangeable evidence.
