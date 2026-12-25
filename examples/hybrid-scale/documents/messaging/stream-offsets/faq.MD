# Stream consumer offsets: faq

This is fictional engineering documentation for retrieval testing, not an operational instruction for a deployed system.

## Evidence contract

> Lag measures the distance between the committed offset and the stream end, not correctness of downstream effects. A consumer that commits too early can report zero lag while losing work. Verify durable application outcomes separately from the broker position metric.

## Related reading

Compare this faq with the [companion page](guide.md); the companion addresses a different question and is not interchangeable evidence.
