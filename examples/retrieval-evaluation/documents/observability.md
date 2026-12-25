# Service observability

## Request correlation

Propagate a trace identifier across service boundaries and include it in related log entries.
That identifier lets an investigator connect events belonging to one request across multiple services.

## Metric cardinality

Do not use user IDs or request IDs as metric labels; they create an unbounded number of time series.
Use bounded labels such as operation name and status class, and put individual identifiers in logs or traces.
