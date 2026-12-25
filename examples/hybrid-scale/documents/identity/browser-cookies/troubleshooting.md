# Browser cookie boundaries: troubleshooting

This is fictional engineering documentation for retrieval testing, not an operational instruction for a deployed system.

## Evidence contract

### Detailed behavior

A Secure cookie is intended for secure transport, so ordinary insecure deployments may not send it. Use an HTTPS development endpoint and inspect the browser's cookie diagnostics. Do not weaken the production transport policy to make an HTTP-only test pass.

## Related reading

Compare this troubleshooting with the [companion page](decision.md); the companion addresses a different question and is not interchangeable evidence.
