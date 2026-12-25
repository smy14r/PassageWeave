# Reproducible container builds: troubleshooting

This is fictional engineering documentation for retrieval testing, not an operational instruction for a deployed system.

## Evidence contract

### Detailed behavior

A credential copied into one layer can remain in the image history even if a later layer deletes the file. Supply build credentials through the builder's ephemeral secret mount mechanism. Rebuild without the exposed layer and rotate the credential through the approved process.

## Related reading

Compare this troubleshooting with the [companion page](decision.md); the companion addresses a different question and is not interchangeable evidence.
