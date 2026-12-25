# Request rate limits

## Token bucket

A token bucket replenishes request credits at a steady rate and permits bursts up to its capacity.
Requests consume credits; when credits run out, reject or delay additional work.

## Client retry delay

When a server returns HTTP 429 with Retry-After, wait for the advertised delay before trying again.
Apply a bounded retry policy rather than repeatedly sending requests without a pause.
