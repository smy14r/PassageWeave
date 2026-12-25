# Cursor pagination contracts: reference

This is fictional engineering documentation for retrieval testing, not an operational instruction for a deployed system.

## Evidence contract

- The fictional `next_cursor` token is bound to the selected sort order, filters, and collection identity. Reusing it with different filters is rejected as an invalid continuation. The token is opaque to callers; its appearance is not a promise about internal database keys.

## Related reading

Compare this reference with the [companion page](troubleshooting.md); the companion addresses a different question and is not interchangeable evidence.
