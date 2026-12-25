# Webhook verification: decision

This is fictional engineering documentation for retrieval testing, not an operational instruction for a deployed system.

Evidence contract
-----------------

Acknowledge after the event is durably accepted into the processing queue or transaction. Slow business processing can occur asynchronously after that boundary. Returning success before durable acceptance risks losing the event if the receiver crashes.

## Related reading

Compare this decision with the [companion page](faq.MD); the companion addresses a different question and is not interchangeable evidence.
