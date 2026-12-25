# API pagination

## Offset pages

Offset pagination skips a fixed number of rows before returning the next page.
Concurrent insertions or deletions can shift row positions and cause a client to skip or repeat records.

## Cursor pages

Use an opaque cursor based on a stable ordering key, with a unique tie-breaker for equal keys.
Keyset pagination continues after the last seen key rather than depending on changing row offsets.
