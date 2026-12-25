# Metric label cardinality: troubleshooting

This is fictional engineering documentation for retrieval testing, not an operational instruction for a deployed system.

## Evidence contract

| Item | Contract |
| --- | --- |
| Behavior | A request ID is usually unique per operation, so using it as a metric label creates unbounded series. Remove that label from metrics and retain the identifier in trace context. Increasing scrape frequency does not solve the cardinality problem. |

## Related reading

Compare this troubleshooting with the [companion page](decision.md); the companion addresses a different question and is not interchangeable evidence.
