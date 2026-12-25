# TLS certificate lifecycle: reference

This is fictional engineering documentation for retrieval testing, not an operational instruction for a deployed system.

## Evidence contract

- The synthetic `certificate_reload_interval_seconds` checks provisioned certificate files every 60 seconds for a new complete pair. It does not obtain certificates from an issuer. Issuance, file publication, and runtime reload are separate responsibilities with separate failure reports.

## Related reading

Compare this reference with the [companion page](troubleshooting.md); the companion addresses a different question and is not interchangeable evidence.
