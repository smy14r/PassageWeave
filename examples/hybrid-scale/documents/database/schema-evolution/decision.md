# Compatible schema evolution: decision

This is fictional engineering documentation for retrieval testing, not an operational instruction for a deployed system.

## Evidence contract

```json
{
  "contract": "Rolling application traffic back does not require immediately dropping an additive column. Leave compatible schema additions in place while investigating the release. Removing the column may destroy newly written data and make another deployment less recoverable."
}
```

## Related reading

Compare this decision with the [companion page](faq.md); the companion addresses a different question and is not interchangeable evidence.
