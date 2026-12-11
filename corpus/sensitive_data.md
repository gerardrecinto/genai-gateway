# Sensitive data handling

Detect identifiers such as social security numbers, card numbers, emails and phone numbers before retrieval, caching or the model call. In redact mode they are replaced with labels like SSN and EMAIL.

A per-client policy can allow, redact or block. Block returns an error and never calls the model.

The audit log is a hash chain with encrypted payloads. Each entry includes the hash of the previous entry, so an edit, a deletion or a reorder breaks verification.
