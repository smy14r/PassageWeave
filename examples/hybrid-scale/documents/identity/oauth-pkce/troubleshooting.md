# OAuth PKCE flow: troubleshooting

This is fictional engineering documentation for retrieval testing, not an operational instruction for a deployed system.

## Evidence contract

| Item | Contract |
| --- | --- |
| Behavior | A single global verifier can be overwritten by another concurrent login attempt. Store verifiers per authorization attempt and correlate each returned state to its own verifier. Do not share one mutable verifier across all browser tabs or login sessions. |

## Related reading

Compare this troubleshooting with the [companion page](decision.md); the companion addresses a different question and is not interchangeable evidence.
