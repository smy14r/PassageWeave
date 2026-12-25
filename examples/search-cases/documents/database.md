# Database operations

## SQLite transactions

SQLite transactions keep related writes together. A commit saves the changes;
a rollback restores the previous state when an operation fails.

## WAL concurrency

Write-ahead logging, or WAL, lets readers continue while a writer appends
changes to a separate log. SQLite still allows only one writer at a time.

## Backup procedure

Use the SQLite backup API to copy a live database consistently. Copying just
the main database file while writes are active is not a reliable backup method.
