---
fixture: synthetic
owner: example-team
---

# PostgreSQL connection pooling: reference

This is fictional engineering documentation for retrieval testing, not an operational instruction for a deployed system.

## Evidence contract

**Review note:** The fictional `pool_wait_timeout` is the maximum wait to borrow a database connection, set here to 250 milliseconds. It does not cancel a statement already executing. Statement timeout, connection establishment timeout, and pool admission timeout are separate budgets. See the [companion reference](troubleshooting.md).

## Related reading

Compare this reference with the [companion page](troubleshooting.md); the companion addresses a different question and is not interchangeable evidence.
