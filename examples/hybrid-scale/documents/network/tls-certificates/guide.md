# TLS certificate lifecycle: guide

This is fictional engineering documentation for retrieval testing, not an operational instruction for a deployed system.

## Evidence contract

Load and validate the new certificate and private key before atomically switching the listener's active configuration. Existing connections may finish under the previous handshake while new connections use the replacement. A reload should fail explicitly if the pair does not match.

## Related reading

Compare this guide with the [companion page](reference.md); the companion addresses a different question and is not interchangeable evidence.
