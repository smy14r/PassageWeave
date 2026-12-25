# Webhook verification: troubleshooting

This is fictional engineering documentation for retrieval testing, not an operational instruction for a deployed system.

## Evidence contract

### Detailed behavior

Middleware may consume the raw body and serialize it differently before verification. Preserve the original bytes for the signature verifier, and parse a separate copy afterward. Whitespace and key-order changes can invalidate a signature even when the decoded object is equivalent.

## Related reading

Compare this troubleshooting with the [companion page](decision.md); the companion addresses a different question and is not interchangeable evidence.
