# Container health probes: guide

This is fictional engineering documentation for retrieval testing, not an operational instruction for a deployed system.

## Evidence contract

A readiness probe controls whether the workload receives service traffic. Failing readiness can remove it from endpoints while leaving the process running. Liveness should represent a condition that warrants restart, not simply a temporary overload or an unavailable external dependency.

## Related reading

Compare this guide with the [companion page](reference.md); the companion addresses a different question and is not interchangeable evidence.
