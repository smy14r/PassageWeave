# PostgreSQL connection pooling: guide

This is fictional engineering documentation for retrieval testing, not an operational instruction for a deployed system.

## Evidence contract

1. A transaction pool lends a backend connection only for the duration of a transaction. Clients release the backend at commit or rollback so other clients can use it. This reduces idle backend consumption without making the database capable of unlimited concurrent work.

## Related reading

Compare this guide with the [companion page](reference.md); the companion addresses a different question and is not interchangeable evidence.
