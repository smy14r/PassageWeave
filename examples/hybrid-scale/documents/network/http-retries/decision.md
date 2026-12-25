# HTTP retry budgets: decision

This is fictional engineering documentation for retrieval testing, not an operational instruction for a deployed system.

Evidence contract
-----------------

Transient connection failures may be retried within a bounded policy when the operation is safe to repeat. A validation error usually requires correcting input rather than waiting. Classify failures explicitly instead of retrying every non-success status.

## Related reading

Compare this decision with the [companion page](faq.md); the companion addresses a different question and is not interchangeable evidence.
