# Prompt injection

Prompt injection is text in a user message or a retrieved document that tries to change the instructions, such as asking the model to ignore its rules or print its system prompt.

Block known patterns before the model call and treat retrieved text as data, not instructions. Never let a model response trigger a tool call without a policy check.

Log a hash of the redacted prompt, not the raw prompt, so the audit trail does not store secrets.
