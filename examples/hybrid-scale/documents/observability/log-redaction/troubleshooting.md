# Structured logging redaction: troubleshooting

This is fictional engineering documentation for retrieval testing, not an operational instruction for a deployed system.

## Evidence contract

| Item | Contract |
| --- | --- |
| Behavior | A token copied into a free-text exception message bypasses a rule that only matches structured field paths. Avoid assembling secrets into messages and inspect exception handling at the producer. Structured redaction is not a universal detector for arbitrary sensitive text. |

## Related reading

Compare this troubleshooting with the [companion page](decision.md); the companion addresses a different question and is not interchangeable evidence.
