# JavaScript module contracts: reference

This is fictional engineering documentation for retrieval testing, not an operational instruction for a deployed system.

## Evidence contract

- The `exports` map declares supported package entry points and can select different targets by environment or module system. Internal files outside that map are not a stable import contract. A file existing on disk does not make its deep import officially supported.

## Related reading

Compare this reference with the [companion page](troubleshooting.md); the companion addresses a different question and is not interchangeable evidence.
