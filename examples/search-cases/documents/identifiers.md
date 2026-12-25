# Configuration identifiers

Set `cache_timeout` before starting the service. Clear the cache after changing
configuration. The default timeout is thirty seconds.

The identifier `the_value` contains a common word separated by an underscore.
Theory and island are whole words: they must not lose the letters "the" or "is".

A retry-policy can use exponential backoff. Punctuation separates search tokens;
an identifier is not necessarily treated as one exact searchable unit.
