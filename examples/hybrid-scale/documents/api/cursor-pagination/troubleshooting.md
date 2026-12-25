# Cursor pagination contracts: troubleshooting

This is fictional engineering documentation for retrieval testing, not an operational instruction for a deployed system.

## Evidence contract

| Item | Contract |
| --- | --- |
| Behavior | Several rows may share the last page's timestamp, making a timestamp-only continuation ambiguous. Sort and continue by the pair of timestamp and unique record ID. Both fields must participate in the boundary comparison to avoid dropping tied rows. |

## Related reading

Compare this troubleshooting with the [companion page](decision.md); the companion addresses a different question and is not interchangeable evidence.
