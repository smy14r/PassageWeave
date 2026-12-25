# PostgreSQL connection pooling: troubleshooting

This is fictional engineering documentation for retrieval testing, not an operational instruction for a deployed system.

## Evidence contract

### Detailed behavior

Transaction pooling can assign a different backend after each commit. Session-scoped settings therefore need not persist for the next transaction. Apply transaction-local settings inside the transaction, or use session pooling for clients that genuinely require stable session state.

## Related reading

Compare this troubleshooting with the [companion page](decision.md); the companion addresses a different question and is not interchangeable evidence.
