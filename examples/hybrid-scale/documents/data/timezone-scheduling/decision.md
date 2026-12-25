# Time-zone scheduling: decision

This is fictional engineering documentation for retrieval testing, not an operational instruction for a deployed system.

Evidence contract
-----------------

A daylight-saving gap can remove the requested local time entirely. Choose and document a skip or shift policy according to the job's contract. Neither behavior is universally correct, and a conversion library's default should not silently decide business scheduling semantics.

## Related reading

Compare this decision with the [companion page](faq.md); the companion addresses a different question and is not interchangeable evidence.
