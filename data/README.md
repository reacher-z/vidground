# Data

This directory documents the input and probe contracts used by the VidGround
filter. It does not redistribute the datasets used in the public preprint.

## Layout

```text
data/
├── raw/        # original downloaded datasets, gitignored
└── filtered/   # VidGround-filtered subsets, gitignored
```

## Paper Scope and Access

The public preprint reports curation of Video-R1-260K. Obtain source data
directly from its responsible maintainers and comply with the applicable
license and access terms. Running this package on another dataset does not
reproduce the paper's reported result.

## Input Format

Each non-empty input line must be a JSON object containing non-empty string
fields `id`, `question`, and `answer`. `options` may be omitted for
open-ended questions; when present it must be an array of non-empty strings.
Unknown fields are retained in the filtered JSONL output.

```json
{
  "id": "example-001",
  "video": "path/to/video.mp4",
  "question": "What happens next?",
  "options": ["A", "B", "C", "D"],
  "answer": "B"
}
```

IDs are the join key between the input and the probe log. They must be unique
after trimming whitespace.

## Text-Only Probe Format

Before filtering, run a text-only probe that receives the question and answer
options without video or image content. Save exactly one JSONL object for
every input ID:

```json
{"id": "example-001", "predictions": ["B"]}
```

`predictions` must be a non-empty array of non-empty strings. One prediction
matches the paper's primary single-pass selection. Several independently
sampled predictions are supported as an explicitly recorded Pass@N-style
probe log.

Predictions must already use the same answer representation as `answer`. The
filter applies Unicode, whitespace, and case normalization, but it does not
infer or extract an answer from a free-form response.

## Filtering

```bash
vidground-filter \
  --input data/raw/input.jsonl \
  --text-only-probes data/raw/text_only_probes.jsonl \
  --output data/filtered/input.vidground.jsonl \
  --audit-output data/filtered/input.vidground.audit.json
```

An example is retained only when none of its supplied text-only predictions
matches its recorded answer. The command rejects duplicate IDs, missing probe
coverage, extra probes, malformed JSON, and output-path collisions.

The audit file contains a schema version and the total, retained, removed,
and probe-prediction counts. It does not store model outputs.
