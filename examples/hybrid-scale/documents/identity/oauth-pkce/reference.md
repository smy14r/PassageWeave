# OAuth PKCE flow: reference

This is fictional engineering documentation for retrieval testing, not an operational instruction for a deployed system.

## Evidence contract

- The `state` value binds the authorization response to the browser's initiating session. The `code_verifier` proves possession during code redemption. Generate and validate them independently; PKCE does not remove the need to correlate a redirect with the expected login attempt.

## Related reading

Compare this reference with the [companion page](troubleshooting.md); the companion addresses a different question and is not interchangeable evidence.
