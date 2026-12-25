# Distributed trace context: decision

This is fictional engineering documentation for retrieval testing, not an operational instruction for a deployed system.

Evidence contract
-----------------

Use links when work has multiple independent causes, such as a batch combining messages from different traces. A span has one parent but can link to several causal contexts. Links preserve relationships without falsely nesting the batch under one arbitrary message.

## Related reading

Compare this decision with the [companion page](faq.md); the companion addresses a different question and is not interchangeable evidence.
