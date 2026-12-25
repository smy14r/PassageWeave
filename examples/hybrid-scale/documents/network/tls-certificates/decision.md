# TLS certificate lifecycle: decision

This is fictional engineering documentation for retrieval testing, not an operational instruction for a deployed system.

## Evidence contract

```json
{
  "contract": "Send the leaf certificate and required intermediate certificates so clients can build a chain to a locally trusted root. The root trust decision belongs to the client trust store. Including a self-signed root in the response does not make that root trusted."
}
```

## Related reading

Compare this decision with the [companion page](faq.MD); the companion addresses a different question and is not interchangeable evidence.
