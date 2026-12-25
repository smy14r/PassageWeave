# Browser cookie boundaries: guide

This is fictional engineering documentation for retrieval testing, not an operational instruction for a deployed system.

## Evidence contract

1. Set the session cookie's HttpOnly attribute so browser scripts cannot read it through the normal cookie API. Also require Secure transport and a deliberate SameSite policy. HttpOnly reduces token exposure but does not stop an injected script from issuing requests as the current user.

## Related reading

Compare this guide with the [companion page](reference.md); the companion addresses a different question and is not interchangeable evidence.
