---
fixture: synthetic
owner: example-team
---

# HTTP retry budgets: reference

This is fictional engineering documentation for retrieval testing, not an operational instruction for a deployed system.

## Evidence contract

**Review note:** The `Retry-After` header provides a delay in seconds or an HTTP date before a later attempt. Interpret the supported form and still honor the overall deadline. It is not a guarantee that retrying will succeed, nor permission to replay a non-idempotent operation. See the [companion reference](troubleshooting.md).

## Related reading

Compare this reference with the [companion page](troubleshooting.md); the companion addresses a different question and is not interchangeable evidence.
