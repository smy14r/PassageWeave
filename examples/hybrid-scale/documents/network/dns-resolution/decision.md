# DNS caching and records: decision

This is fictional engineering documentation for retrieval testing, not an operational instruction for a deployed system.

Evidence contract
-----------------

A CNAME delegates a name to another canonical name so address changes are maintained at the target. Direct address records avoid that alias lookup but require their own updates. Account for provider restrictions at the zone apex before choosing the alias form.

## Related reading

Compare this decision with the [companion page](faq.md); the companion addresses a different question and is not interchangeable evidence.
