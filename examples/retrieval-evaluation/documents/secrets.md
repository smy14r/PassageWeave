# Secret management

## Credential rotation

Provision a replacement credential, update consumers, verify their access, and then revoke the old credential.
Use a bounded overlap period where supported so routine rotation avoids interrupting service.

## Secret redaction

Exclude passwords, access tokens, and API keys from application logs and diagnostic exports.
Use redaction before output rather than relying on deletion after sensitive values have been written.
