# Evaluation gates

An evaluation gate runs a fixed set of questions before a release and fails the build when quality drops. Track retrieval recall, groundedness, refusal accuracy on unanswerable questions, and p95 latency.

Compare each run with a stored baseline and fail on any metric that falls more than the allowed tolerance. Change the baseline only in a reviewed pull request.

Re-run the gate when the prompt, the model, the corpus or the retrieval settings change. Record the prompt version with each run so a regression can be traced.
