# Database backup operations

## Consistent live backup

Use the SQLite backup API to create a consistent copy while the database is running.
Copying only the main file during active writes can omit changes in the journal.

## Restore rehearsal

Restore a saved database copy into an isolated test environment on a regular schedule.
Check record counts and run application queries; a completed copy alone does not prove recoverability.
