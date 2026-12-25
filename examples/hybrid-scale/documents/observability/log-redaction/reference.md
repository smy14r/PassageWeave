# Structured logging redaction: reference

This is fictional engineering documentation for retrieval testing, not an operational instruction for a deployed system.

## Evidence contract

- The example `redaction_field_paths` lists structured paths such as headers.authorization and payload.access_token. Matching replaces the value with a redaction marker before export. It does not guarantee that the same secret cannot appear in an unrelated free-text message.

## Related reading

Compare this reference with the [companion page](troubleshooting.md); the companion addresses a different question and is not interchangeable evidence.
