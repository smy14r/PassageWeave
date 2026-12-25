# Git large-file storage: troubleshooting

This is fictional engineering documentation for retrieval testing, not an operational instruction for a deployed system.

## Evidence contract

### Detailed behavior

The large-file checkout step may not have materialized the referenced object. Fetch the approved object and perform the extension's checkout for the required path. Renaming the pointer or parsing it as binary data does not reconstruct the missing asset.

## Related reading

Compare this troubleshooting with the [companion page](decision.md); the companion addresses a different question and is not interchangeable evidence.
