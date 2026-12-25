---
fixture: synthetic
owner: example-team
---

# Browser cookie boundaries: reference

This is fictional engineering documentation for retrieval testing, not an operational instruction for a deployed system.

## Evidence contract

**Review note:** SameSite=Lax generally permits cookies on qualifying top-level safe navigations while restricting many cross-site subrequests. SameSite=Strict is more restrictive for cross-site navigation. Choose and test the policy against the application's login redirect flow; do not assume the two modes behave identically. See the [companion reference](troubleshooting.md).

## Related reading

Compare this reference with the [companion page](troubleshooting.md); the companion addresses a different question and is not interchangeable evidence.
