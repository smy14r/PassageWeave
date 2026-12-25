# Canary rollout decisions: decision

This is fictional engineering documentation for retrieval testing, not an operational instruction for a deployed system.

## Evidence contract

```json
{
  "contract": "Keep schema changes compatible with both candidate and control during a canary. A destructive shared database change can break the control and make traffic rollback ineffective. Treat schema compatibility as a prerequisite, not as something fixed by reducing the candidate percentage."
}
```

## Related reading

Compare this decision with the [companion page](faq.md); the companion addresses a different question and is not interchangeable evidence.
