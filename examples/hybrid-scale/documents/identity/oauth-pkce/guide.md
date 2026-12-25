# OAuth PKCE flow: guide

This is fictional engineering documentation for retrieval testing, not an operational instruction for a deployed system.

## Evidence contract

Generate a fresh code verifier and send its S256 challenge in the authorization request. Redeem the returned authorization code with that verifier. PKCE binds redemption to the initiating client without relying on a secret embedded in a public application.

## Related reading

Compare this guide with the [companion page](reference.md); the companion addresses a different question and is not interchangeable evidence.
