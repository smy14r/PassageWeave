# OAuth PKCE flow: decision

This is fictional engineering documentation for retrieval testing, not an operational instruction for a deployed system.

## Evidence contract

```json
{
  "contract": "A secret shipped inside a public client cannot be treated as confidential. Use the public-client authorization flow with PKCE rather than embedding a reusable shared secret. A server-side confidential client has a different credential boundary and deployment model."
}
```

## Related reading

Compare this decision with the [companion page](faq.md); the companion addresses a different question and is not interchangeable evidence.
