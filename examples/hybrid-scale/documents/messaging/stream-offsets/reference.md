# Stream consumer offsets: reference

This is fictional engineering documentation for retrieval testing, not an operational instruction for a deployed system.

## Evidence contract

- The stream client setting `max_poll_interval_ms` bounds the gap between consumer polls. In this example it is 300000 milliseconds. Exceeding the interval can trigger reassignment even if heartbeats continue; it is distinct from the broker's heartbeat session timeout.

## Related reading

Compare this reference with the [companion page](troubleshooting.md); the companion addresses a different question and is not interchangeable evidence.
