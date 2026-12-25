# Browser cookie boundaries: decision

This is fictional engineering documentation for retrieval testing, not an operational instruction for a deployed system.

Evidence contract
-----------------

A broad Domain attribute shares the cookie with more hosts and widens the trust boundary. Prefer a host-only cookie when cross-subdomain sharing is not required. Independent applications should not receive a session token merely because their names share a parent domain.

## Related reading

Compare this decision with the [companion page](faq.md); the companion addresses a different question and is not interchangeable evidence.
