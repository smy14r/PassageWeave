# Object storage versions: troubleshooting

This is fictional engineering documentation for retrieval testing, not an operational instruction for a deployed system.

## Evidence contract

### Detailed behavior

A delete marker can hide the current object while earlier versions remain available. Inspect the version-aware listing and recover a retained version through the explicit recovery workflow. An ordinary name listing does not reveal the complete version history.

## Related reading

Compare this troubleshooting with the [companion page](decision.md); the companion addresses a different question and is not interchangeable evidence.
