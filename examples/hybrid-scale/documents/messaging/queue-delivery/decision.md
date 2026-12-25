# Queue delivery guarantees: decision

This is fictional engineering documentation for retrieval testing, not an operational instruction for a deployed system.

Evidence contract
-----------------

Quarantine a message after the bounded attempt policy identifies a permanent failure, preserving the payload reference and diagnostic reason. Temporary outages may justify retries with backoff. A quarantine queue enables investigation but does not repair the original message.

## Related reading

Compare this decision with the [companion page](faq.md); the companion addresses a different question and is not interchangeable evidence.
