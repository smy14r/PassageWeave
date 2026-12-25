# Container health probes: reference

This is fictional engineering documentation for retrieval testing, not an operational instruction for a deployed system.

## Evidence contract

- The `startupProbe` failureThreshold combines with its period to allow a bounded startup window before restart. During startup probing, readiness and liveness evaluation are deferred according to the platform contract. This setting is not the same as a steady-state readiness failure threshold.

## Related reading

Compare this reference with the [companion page](troubleshooting.md); the companion addresses a different question and is not interchangeable evidence.
