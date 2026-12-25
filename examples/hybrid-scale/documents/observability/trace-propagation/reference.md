---
fixture: synthetic
owner: example-team
---

# Distributed trace context: reference

This is fictional engineering documentation for retrieval testing, not an operational instruction for a deployed system.

## Evidence contract

**Review note:** The `traceparent` header carries the trace identifier, parent span identifier, version, and trace flags under its standard format. Validate the format before accepting it. It does not carry the full trace data, user permissions, or a trusted authentication identity. See the [companion reference](troubleshooting.md).

## Related reading

Compare this reference with the [companion page](troubleshooting.md); the companion addresses a different question and is not interchangeable evidence.
