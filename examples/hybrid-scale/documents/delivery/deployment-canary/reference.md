# Canary rollout decisions: reference

This is fictional engineering documentation for retrieval testing, not an operational instruction for a deployed system.

## Evidence contract

- The fictional `canary_min_requests` requires at least 200 observed candidate requests before considering promotion. Error and latency checks must also pass. This sample floor prevents promotion based on almost no traffic but is not a claim of statistical significance.

## Related reading

Compare this reference with the [companion page](troubleshooting.md); the companion addresses a different question and is not interchangeable evidence.
