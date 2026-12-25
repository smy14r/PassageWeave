# Stream consumer offsets: decision

This is fictional engineering documentation for retrieval testing, not an operational instruction for a deployed system.

## Evidence contract

```json
{
  "contract": "A single key remains assigned to one partition, so adding partitions does not automatically parallelize that key's ordered work. Consider whether the key can be safely subdivided or the processing cost reduced. Preserve ordering requirements instead of scattering related records arbitrarily."
}
```

## Related reading

Compare this decision with the [companion page](faq.MD); the companion addresses a different question and is not interchangeable evidence.
