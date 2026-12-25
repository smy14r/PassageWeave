# Compatible schema evolution: reference

This is fictional engineering documentation for retrieval testing, not an operational instruction for a deployed system.

## Evidence contract

- The example `backfill_batch_rows` setting limits each migration transaction to 500 rows. Commit between batches and record progress with a stable key. It bounds lock duration and retry scope; it does not guarantee completion within a fixed wall-clock time.

## Related reading

Compare this reference with the [companion page](troubleshooting.md); the companion addresses a different question and is not interchangeable evidence.
