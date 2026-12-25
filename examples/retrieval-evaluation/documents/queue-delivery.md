# Queue delivery semantics

## At-least-once delivery

A consumer can receive a message again if it crashes before acknowledging successful processing.
Duplicate delivery is expected under at-least-once semantics even when the broker is functioning correctly.

## Idempotent consumer

Record a message's stable identifier alongside its business effect in one database transaction.
If that identifier is already committed, acknowledge the duplicate without repeating the effect.
