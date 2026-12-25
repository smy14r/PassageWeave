# Object storage versions: decision

This is fictional engineering documentation for retrieval testing, not an operational instruction for a deployed system.

Evidence contract
-----------------

Multipart completion makes the assembled object available, but the service's multipart ETag is not assumed to be a whole-file checksum. Store and verify an explicit content digest when end-to-end integrity matters. Do not compare multipart ETags with a local file MD5.

## Related reading

Compare this decision with the [companion page](faq.MD); the companion addresses a different question and is not interchangeable evidence.
