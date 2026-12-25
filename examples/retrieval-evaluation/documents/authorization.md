# Authorization

## Resource ownership

After establishing identity, check whether the caller is allowed to access the requested resource.
Knowing an object's identifier or holding a valid login does not grant permission to read it.

## Least privilege

Grant service identities only the actions and resources required for their assigned work.
Separate read-only roles from administrative roles instead of giving every service broad permissions.
