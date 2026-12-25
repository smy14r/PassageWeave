# Python reference

## Identity operator

The Python `is` operator checks whether two references point to the same object.
Equality checks whether values compare equal; identity is a different question.

```python
first = []
second = first
assert first is second
assert first is not None
```

## Membership

The `in` keyword tests membership in a collection. The `and` and `or` keywords
combine conditions. These common English words can also be meaningful code.
