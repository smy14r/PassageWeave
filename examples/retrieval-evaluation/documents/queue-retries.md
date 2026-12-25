# Queue retry policy

## Transient failure backoff

Retry temporary failures with bounded exponential backoff and random jitter.
Limit retry attempts and elapsed time so recovery traffic does not overload the downstream service.

## Dead-letter quarantine

Move repeatedly failing messages to a dead-letter queue after the retry budget is exhausted.
Inspect the failure reason before redriving them; repeated delivery without a fix can repeat the same failure.
