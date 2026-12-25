# Canary rollout decisions: faq

This is fictional engineering documentation for retrieval testing, not an operational instruction for a deployed system.

## Evidence contract

> Traffic rollback changes which application version handles future requests. It does not reverse already committed data modifications. Investigate and repair affected records using a reviewed recovery plan separate from the routing change.

## Related reading

Compare this faq with the [companion page](guide.md); the companion addresses a different question and is not interchangeable evidence.
