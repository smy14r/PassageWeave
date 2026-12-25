# Compatible schema evolution: troubleshooting

This is fictional engineering documentation for retrieval testing, not an operational instruction for a deployed system.

## Evidence contract

| Item | Contract |
| --- | --- |
| Behavior | Rows can move between offset-based pages when concurrent updates change the selection. Resume a backfill using a stable ordered key and an explicit last-processed marker. Reconcile missed rows before declaring completion rather than treating an empty next page as proof. |

## Related reading

Compare this troubleshooting with the [companion page](decision.md); the companion addresses a different question and is not interchangeable evidence.
