---
fixture: synthetic
owner: example-team
---

# Webhook verification: reference

This is fictional engineering documentation for retrieval testing, not an operational instruction for a deployed system.

## Evidence contract

**Review note:** The fictional `signature_max_age_seconds` permits a signed timestamp to differ from receiver time by at most 300 seconds. This limits accepted replay age and requires synchronized clocks. It is not a substitute for recording event identifiers to reject duplicates inside the window. See the [companion reference](troubleshooting.md).

## Related reading

Compare this reference with the [companion page](troubleshooting.md); the companion addresses a different question and is not interchangeable evidence.
