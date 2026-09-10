# Evaluation Status

The public preprint reports evaluation on VideoMME, VideoMMMU, and MMVU at
16, 32, and 64 sampled frames. It also reports image-QA checks on MME, MMMU,
and MMBench. See the [public preprint](https://arxiv.org/abs/2604.05117) for
the exact benchmark settings and reported results.

This repository includes only small, framework-independent helpers such as
normalized exact-match accuracy. It does not include evaluation runners,
benchmark adapters, model checkpoints, or scripts that regenerate the paper
tables. Therefore, the repository does not claim artifact-level reproduction
of the reported metrics.

Any future evaluator should record its data version, model checkpoint, frame
sampling, prompt, scoring procedure, and hardware so that results can be
audited.
