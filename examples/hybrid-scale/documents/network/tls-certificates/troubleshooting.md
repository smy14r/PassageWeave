# TLS certificate lifecycle: troubleshooting

This is fictional engineering documentation for retrieval testing, not an operational instruction for a deployed system.

## Evidence contract

| Item | Contract |
| --- | --- |
| Behavior | The requested hostname must match a subject alternative name in the leaf certificate. A trusted issuer and an unexpired date do not establish hostname identity. Provision a certificate covering the actual endpoint rather than disabling hostname verification. |

## Related reading

Compare this troubleshooting with the [companion page](decision.md); the companion addresses a different question and is not interchangeable evidence.
