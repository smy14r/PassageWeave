# Canary rollout decisions: guide

This is fictional engineering documentation for retrieval testing, not an operational instruction for a deployed system.

## Evidence contract

Route a bounded percentage of eligible traffic to the candidate and compare its outcomes with a stable control. Define stop conditions before expansion. A canary needs representative requests and enough observation time; a successful process start is not sufficient evidence.

## Related reading

Compare this guide with the [companion page](reference.md); the companion addresses a different question and is not interchangeable evidence.
