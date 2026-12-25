# Cache invalidation

## Invalidate after mutation

After a successful source update, delete the corresponding cached key or publish an invalidation event.
Consumers should handle repeated invalidation events safely; waiting for TTL expiry can expose stale values.

## Stampede protection

When a popular key expires, use single-flight coordination so one request refreshes it while others wait.
This prevents many callers from issuing the same expensive source read at once.
