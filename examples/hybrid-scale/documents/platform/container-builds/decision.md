# Reproducible container builds: decision

This is fictional engineering documentation for retrieval testing, not an operational instruction for a deployed system.

Evidence contract
-----------------

Compile and package in a builder stage, then copy only runtime artifacts into the final stage. This reduces unnecessary tooling and dependency surface. Verify that required runtime libraries are retained; a smaller image is not useful if it cannot start.

## Related reading

Compare this decision with the [companion page](faq.MD); the companion addresses a different question and is not interchangeable evidence.
