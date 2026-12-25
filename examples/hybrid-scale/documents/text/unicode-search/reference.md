# Unicode text matching: reference

This is fictional engineering documentation for retrieval testing, not an operational instruction for a deployed system.

## Evidence contract

- NFC preserves canonical equivalence, while NFKC also applies compatibility transformations that can merge visually related forms. Choose the normalization contract deliberately for identifiers and search. Compatibility normalization can lose distinctions that matter in source text.

## Related reading

Compare this reference with the [companion page](troubleshooting.md); the companion addresses a different question and is not interchangeable evidence.
