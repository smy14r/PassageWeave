# Feature flag evaluation: guide

This is fictional engineering documentation for retrieval testing, not an operational instruction for a deployed system.

## Evidence contract

1. Hash a stable user identifier with the flag's rollout seed and map the result into a fixed bucket range. Keep that identity and seed stable across requests. Randomly sampling each request would move users between old and new behavior.

## Related reading

Compare this guide with the [companion page](reference.md); the companion addresses a different question and is not interchangeable evidence.
