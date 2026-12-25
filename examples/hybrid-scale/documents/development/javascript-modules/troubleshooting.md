# JavaScript module contracts: troubleshooting

This is fictional engineering documentation for retrieval testing, not an operational instruction for a deployed system.

## Evidence contract

| Item | Contract |
| --- | --- |
| Behavior | The runtime may require an explicit file extension in relative ES module imports. Use the documented runtime resolution rules instead of assuming bundler extension inference applies. A build tool resolving the import successfully does not prove that direct runtime execution will resolve it. |

## Related reading

Compare this troubleshooting with the [companion page](decision.md); the companion addresses a different question and is not interchangeable evidence.
