# Markdown formatting

## Deployment checklist

- Validate the manifest.
- Upload the package.
  - Include the release notes.
  - Include the license.
- Verify the checksum.

## Status table

| Component | State |
|---|---|
| Scheduler | Healthy |
| Worker | Waiting |

## Operator warning

> Never publish credentials in release notes.
>
> Keep secret values outside the package.

## Oversized code block

```text
This fenced block is deliberately longer than the 200-character inspection target.
Its lines should stay together instead of being split into unrelated fragments.
The oversized marker explains why a chunk can exceed the requested soft limit.
These are sample instructions, not commands that DocPilot executes.
```
