# Canary rollout decisions: troubleshooting

This is fictional engineering documentation for retrieval testing, not an operational instruction for a deployed system.

## Evidence contract

| Item | Contract |
| --- | --- |
| Behavior | Aggregate metrics can hide a regression restricted to one traffic segment. Compare relevant bounded cohorts between candidate and control, and ensure that the affected segment reaches the canary. A low overall error rate does not rule out concentrated failures. |

## Related reading

Compare this troubleshooting with the [companion page](decision.md); the companion addresses a different question and is not interchangeable evidence.
