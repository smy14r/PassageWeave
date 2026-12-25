# Cursor pagination contracts: decision

This is fictional engineering documentation for retrieval testing, not an operational instruction for a deployed system.

## Evidence contract

```json
{
  "contract": "Offset pagination is simple for small stable datasets and interfaces that require numbered pages. Cursor pagination better supports large changing collections but does not naturally provide arbitrary page numbers. Choose based on consistency and navigation needs rather than treating cursors as universally superior."
}
```

## Related reading

Compare this decision with the [companion page](faq.md); the companion addresses a different question and is not interchangeable evidence.
