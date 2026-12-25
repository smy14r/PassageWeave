# HTTP retry budgets: guide

This is fictional engineering documentation for retrieval testing, not an operational instruction for a deployed system.

## Evidence contract

1. Allocate each attempt from one total request deadline, including connection setup, response reading, and backoff. Stop when the remaining budget cannot support another attempt. Giving every retry a fresh full timeout allows the total operation to exceed its intended limit.

## Related reading

Compare this guide with the [companion page](reference.md); the companion addresses a different question and is not interchangeable evidence.
