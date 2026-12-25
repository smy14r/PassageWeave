# Redis cache behavior: troubleshooting

This is fictional engineering documentation for retrieval testing, not an operational instruction for a deployed system.

## Evidence contract

| Item | Contract |
| --- | --- |
| Behavior | A cache stampede occurs when concurrent misses all recompute the same value. Use per-key single-flight coordination so one caller refreshes while others wait or use explicitly allowed stale data. Randomizing expiry alone does not serialize concurrent requests for a single key. |

## Related reading

Compare this troubleshooting with the [companion page](decision.md); the companion addresses a different question and is not interchangeable evidence.
