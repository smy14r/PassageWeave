# Webhook verification: guide

This is fictional engineering documentation for retrieval testing, not an operational instruction for a deployed system.

## Evidence contract

1. Verify the provider's signature against the original request bytes before decoding or reformatting the payload. Canonicalizing JSON after receipt may change the signed byte sequence. Only process the event after verification succeeds using the configured provider contract.

## Related reading

Compare this guide with the [companion page](reference.md); the companion addresses a different question and is not interchangeable evidence.
