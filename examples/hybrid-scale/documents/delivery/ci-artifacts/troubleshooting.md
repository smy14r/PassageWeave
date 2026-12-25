# CI artifact provenance: troubleshooting

This is fictional engineering documentation for retrieval testing, not an operational instruction for a deployed system.

## Evidence contract

| Item | Contract |
| --- | --- |
| Behavior | The deployment record can identify the old digest while the underlying artifact has been deleted. Retain release artifacts for the required rollback window and verify availability during release review. A reference in metadata is not a recoverable binary. |

## Related reading

Compare this troubleshooting with the [companion page](decision.md); the companion addresses a different question and is not interchangeable evidence.
