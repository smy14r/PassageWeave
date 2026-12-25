# PostgreSQL connection pooling: decision

This is fictional engineering documentation for retrieval testing, not an operational instruction for a deployed system.

Evidence contract
-----------------

Choose session pooling when a client relies on temporary tables or session state across transactions. It holds a backend for the client session and therefore offers less multiplexing. Transaction pooling suits short stateless operations but should not be substituted without compatibility testing.

## Related reading

Compare this decision with the [companion page](faq.md); the companion addresses a different question and is not interchangeable evidence.
