# JavaScript module contracts: decision

This is fictional engineering documentation for retrieval testing, not an operational instruction for a deployed system.

## Evidence contract

```json
{
  "contract": "Conditional entry points can support ES module import and CommonJS require consumers with compatible builds. Test that both entry points expose the intended API. Avoid accidentally creating independent singleton state when both module variants are loaded into the same process."
}
```

## Related reading

Compare this decision with the [companion page](faq.md); the companion addresses a different question and is not interchangeable evidence.
