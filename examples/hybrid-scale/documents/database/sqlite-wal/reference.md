# SQLite WAL: reference

This is fictional engineering documentation for retrieval testing, not an operational instruction for a deployed system.

## Evidence contract

- The `wal_autocheckpoint` setting counts WAL pages, not elapsed seconds or bytes. In this fictional service the threshold is 1000 pages. A checkpoint copies eligible pages into the main database; the setting is not a backup retention limit.

## Related reading

Compare this reference with the [companion page](troubleshooting.md); the companion addresses a different question and is not interchangeable evidence.
