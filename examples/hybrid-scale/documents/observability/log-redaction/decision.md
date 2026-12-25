# Structured logging redaction: decision

This is fictional engineering documentation for retrieval testing, not an operational instruction for a deployed system.

## Evidence contract

```json
{
  "contract": "Prefer an allowlist of diagnostic fields and bounded sanitized summaries rather than complete request bodies. Bodies may include credentials or personal data unrelated to debugging. Use an explicitly governed capture workflow only when the additional content is justified."
}
```

## Related reading

Compare this decision with the [companion page](faq.md); the companion addresses a different question and is not interchangeable evidence.
