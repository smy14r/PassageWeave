# Metric label cardinality: guide

This is fictional engineering documentation for retrieval testing, not an operational instruction for a deployed system.

## Evidence contract

Use bounded labels such as route templates, status classes, and service names rather than user identifiers or raw URLs. Each unique label combination creates another series. Put high-cardinality diagnostic identifiers in traces or appropriately governed logs instead.

## Related reading

Compare this guide with the [companion page](reference.md); the companion addresses a different question and is not interchangeable evidence.
