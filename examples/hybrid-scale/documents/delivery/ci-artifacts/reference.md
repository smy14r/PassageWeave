# CI artifact provenance: reference

This is fictional engineering documentation for retrieval testing, not an operational instruction for a deployed system.

## Evidence contract

- The example `artifact_retention_days` retains ordinary CI outputs for 14 days. Release artifacts needed for rollback use a separate retention policy. A successful pipeline does not exempt its temporary artifacts from expiration.

## Related reading

Compare this reference with the [companion page](troubleshooting.md); the companion addresses a different question and is not interchangeable evidence.
