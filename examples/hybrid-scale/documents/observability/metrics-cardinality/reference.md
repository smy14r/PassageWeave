# Metric label cardinality: reference

This is fictional engineering documentation for retrieval testing, not an operational instruction for a deployed system.

## Evidence contract

- The fictional `histogram_bucket_seconds` defines latency boundaries at 0.05, 0.1, 0.5, 1, and 5 seconds. Buckets determine resolution around observed durations. They are not percentile values and should be chosen near the service's decision thresholds.

## Related reading

Compare this reference with the [companion page](troubleshooting.md); the companion addresses a different question and is not interchangeable evidence.
