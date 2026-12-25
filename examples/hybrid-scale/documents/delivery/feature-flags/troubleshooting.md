# Feature flag evaluation: troubleshooting

This is fictional engineering documentation for retrieval testing, not an operational instruction for a deployed system.

## Evidence contract

### Detailed behavior

Components may refresh configuration at different moments during the request. Pin one flag snapshot for the request and propagate the selected decision when downstream behavior depends on it. Re-evaluating against changing snapshots can create a mixed feature state.

## Related reading

Compare this troubleshooting with the [companion page](decision.md); the companion addresses a different question and is not interchangeable evidence.
