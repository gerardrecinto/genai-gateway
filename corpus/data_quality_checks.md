# Data quality checks for retrieval

Check the corpus before indexing. Reject empty files, chunks under 8 words, chunks over 160 words, and the same text appearing under two sources.

Duplicates skew BM25 scores because the same passage is counted twice in document frequency. Very short chunks match a single common word and crowd out better passages.

Run the check in CI so a bad document cannot reach the index.
