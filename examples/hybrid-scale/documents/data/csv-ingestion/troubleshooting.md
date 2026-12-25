# CSV ingestion contracts: troubleshooting

This is fictional engineering documentation for retrieval testing, not an operational instruction for a deployed system.

## Evidence contract

| Item | Contract |
| --- | --- |
| Behavior | A UTF-8 byte-order mark may appear before the first header. Decode using the documented BOM-aware input contract when that format is accepted. Removing arbitrary characters from every column name is not a safe substitute for handling the encoding boundary. |

## Related reading

Compare this troubleshooting with the [companion page](decision.md); the companion addresses a different question and is not interchangeable evidence.
