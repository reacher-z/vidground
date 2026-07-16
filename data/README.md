# Data

This directory holds input-format and curation instructions. It does not
redistribute the datasets used in the public preprint.

## Layout
```
data/
├── raw/        # original downloaded datasets (gitignored)
└── filtered/   # VidGround-filtered subsets (gitignored)
```

## Paper scope and data access

The public preprint reports curation of Video-R1-260K. This repository does
not include that dataset, its download adapter, or any redistribution rights.
Obtain source data only from its responsible maintainers and comply with its
license and access terms. The curation CLI accepts any compatible JSONL input;
using it on another dataset does not reproduce the paper's result.

## Expected format
Each example should be a JSON line with at minimum:
```json
{
  "id": "...",
  "video": "path/to/video.mp4",
  "question": "...",
  "options": ["A", "B", "C", "D"],
  "answer": "B"
}
```

## Text-only probe format

Before filtering, run a text-only probe that receives the question and answer
options without video or image content. Save exactly one JSONL object for every
input `id`; `predictions` may contain one answer for the paper's single-pass
selection or several independently sampled answers for an explicitly audited
Pass@N-style analysis.

```json
{"id": "...", "predictions": ["B"]}
```

Predictions must already use the same answer representation as `answer` in the
input data. The CLI intentionally does not infer an answer from a free-form
model response.

## Filtering

```bash
python scripts/filter_visually_grounded.py \
  --input data/raw/input.jsonl \
  --text-only-probes data/raw/text_only_probes.jsonl \
  --output data/filtered/input.vidground.jsonl \
  --audit-output data/filtered/input.vidground.audit.json
```

The command rejects duplicate IDs, missing probe coverage, and extra probes.
The audit file records input, retained, removed, and probe-prediction counts.
