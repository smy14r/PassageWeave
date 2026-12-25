# Stream consumer offsets: troubleshooting

This is fictional engineering documentation for retrieval testing, not an operational instruction for a deployed system.

## Evidence contract

| Item | Contract |
| --- | --- |
| Behavior | A partition reassignment starts the new owner from the last committed position. Records processed after that position but not committed may be replayed. Flush completed work and commit safe offsets before relinquishing ownership, without claiming that a rebalance eliminates replay. |

## Related reading

Compare this troubleshooting with the [companion page](decision.md); the companion addresses a different question and is not interchangeable evidence.
