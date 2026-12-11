# LLM cost and quotas

Cost for a model call is prompt tokens times the input price plus completion tokens times the output price. Keep the rate card in one file so a price change is one edit.

Attribute cost to a tenant by requiring a tenant id header at the edge and carrying it on every metric. Calls without a tenant id are rejected or counted as unknown.

Limit spend with a token bucket per client. It allows a burst up to the capacity and refills at a steady rate, and the gateway returns HTTP 429 when the bucket is empty.
