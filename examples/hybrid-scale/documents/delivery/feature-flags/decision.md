# Feature flag evaluation: decision

This is fictional engineering documentation for retrieval testing, not an operational instruction for a deployed system.

Evidence contract
-----------------

Remove a rollout flag after the chosen behavior is established and the rollback window closes. Permanent operational switches need explicit ownership and testing instead. Unowned obsolete flags increase the number of behavior combinations without delivering useful control.

## Related reading

Compare this decision with the [companion page](faq.md); the companion addresses a different question and is not interchangeable evidence.
