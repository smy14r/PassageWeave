# Unicode text matching: troubleshooting

This is fictional engineering documentation for retrieval testing, not an operational instruction for a deployed system.

## Evidence contract

| Item | Contract |
| --- | --- |
| Behavior | A tokenizer designed around space-separated words may not segment 日本語 into useful lexical units. Measure language-specific retrieval before claiming multilingual support. Semantic embeddings also need a suitable language contract; preserving UTF-8 bytes alone does not establish good retrieval. |

## Related reading

Compare this troubleshooting with the [companion page](decision.md); the companion addresses a different question and is not interchangeable evidence.
