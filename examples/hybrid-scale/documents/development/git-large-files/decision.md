# Git large-file storage: decision

This is fictional engineering documentation for retrieval testing, not an operational instruction for a deployed system.

Evidence contract
-----------------

Use Git-linked large-file storage when the binary is a versioned source input that belongs with a revision. Use an artifact service for outputs produced by a build. Mixing these roles increases repository burden and obscures which inputs are needed to reproduce an output.

## Related reading

Compare this decision with the [companion page](faq.md); the companion addresses a different question and is not interchangeable evidence.
