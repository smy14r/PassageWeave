# Unicode text matching: guide

This is fictional engineering documentation for retrieval testing, not an operational instruction for a deployed system.

## Evidence contract

A character such as café can use a precomposed accented letter or a base letter plus a combining mark. Unicode normalization maps equivalent sequences according to the chosen form. Byte equality alone does not guarantee visually equivalent text will match.

## Related reading

Compare this guide with the [companion page](reference.md); the companion addresses a different question and is not interchangeable evidence.
