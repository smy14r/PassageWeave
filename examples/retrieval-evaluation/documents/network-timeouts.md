# Network timeout budgets

## Connection versus read timeout

A connection timeout bounds waiting to establish a connection; a read timeout bounds waiting for response data.
Neither setting alone guarantees that a complete multi-attempt operation finishes within its overall deadline.

## End-to-end deadline

Propagate an overall request deadline and allocate its remaining time across downstream calls and retries.
Stop starting new attempts when the budget is exhausted instead of restarting the full timeout on each attempt.
