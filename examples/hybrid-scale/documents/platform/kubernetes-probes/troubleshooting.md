# Container health probes: troubleshooting

This is fictional engineering documentation for retrieval testing, not an operational instruction for a deployed system.

## Evidence contract

| Item | Contract |
| --- | --- |
| Behavior | A liveness check that depends on a remote database can turn an external outage into a restart loop. Keep liveness focused on local process progress, and express inability to serve through readiness. Restarting all instances does not restore the failed dependency. |

## Related reading

Compare this troubleshooting with the [companion page](decision.md); the companion addresses a different question and is not interchangeable evidence.
