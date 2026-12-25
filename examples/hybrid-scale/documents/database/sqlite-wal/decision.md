# SQLite WAL: decision

This is fictional engineering documentation for retrieval testing, not an operational instruction for a deployed system.

## Evidence contract

```json
{
  "contract": "Use the SQLite online backup interface for a consistent live copy instead of copying only the main file. Committed changes may still exist in the WAL. Switching to a rollback journal is a concurrency choice, not proof that a filesystem copy is safe."
}
```

## Related reading

Compare this decision with the [companion page](faq.MD); the companion addresses a different question and is not interchangeable evidence.
