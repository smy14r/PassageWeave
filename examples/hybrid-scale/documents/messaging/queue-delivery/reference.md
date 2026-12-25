---
fixture: synthetic
owner: example-team
---

# Queue delivery guarantees: reference

This is fictional engineering documentation for retrieval testing, not an operational instruction for a deployed system.

## Evidence contract

**Review note:** The example `visibility_timeout_seconds` is 90 seconds: a received message stays hidden from other consumers during that lease. Extend the lease for longer work, and acknowledge only after durable completion. This timer does not measure how long a message is retained in the queue. See the [companion reference](troubleshooting.md).

## Related reading

Compare this reference with the [companion page](troubleshooting.md); the companion addresses a different question and is not interchangeable evidence.
