# Authentication

## Token verification

Verify a token's signature, issuer, audience, and expiration before accepting the claimed identity.
A decoded payload is not proof of authenticity; reject expired or incorrectly signed tokens.

## Session termination

Ending a server-side session requires invalidating its session record and removing the browser cookie.
A self-contained access token may remain usable until expiry unless the verifier supports revocation.
