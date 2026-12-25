# Queue delivery guarantees: guide

This is fictional engineering documentation for retrieval testing, not an operational instruction for a deployed system.

## Evidence contract

1. Record a stable event identifier in the same durable transaction as the business side effect. A duplicate identifier then returns the previously recorded outcome without repeating the effect. Acknowledging a message alone is not an exactly-once processing guarantee.

## Related reading

Compare this guide with the [companion page](reference.md); the companion addresses a different question and is not interchangeable evidence.
