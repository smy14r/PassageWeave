# Cache expiration

## Time-to-live

A TTL limits how long a cached entry remains reusable before it expires.
Expiration bounds entry lifetime, but it does not instantly remove an outdated value when the source changes.

## Memory eviction

When cache memory is full, an eviction policy removes entries to free capacity, possibly before their TTL ends.
An LRU policy prefers removing entries that have not been accessed recently.
