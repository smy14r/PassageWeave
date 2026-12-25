# Structured logging redaction: guide

This is fictional engineering documentation for retrieval testing, not an operational instruction for a deployed system.

## Evidence contract

Log approved structured fields and redact authorization credentials before serialization or export. Preserve route, status, duration, and a non-secret request identifier. Redaction should operate at the logging boundary, not rely on every caller remembering to sanitize strings.

## Related reading

Compare this guide with the [companion page](reference.md); the companion addresses a different question and is not interchangeable evidence.
