# Database schema migrations

## Expand and contract

Add a new column without removing the old one, deploy compatible readers, and backfill existing rows.
Remove the obsolete column only after every application instance stops depending on it.

## Destructive migration recovery

Switching application traffic to an older release does not recreate data dropped by a schema migration.
Use a tested data restoration plan or a compatible forward repair when a migration destroys information.
