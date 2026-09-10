# Changelog

All notable changes to this project are documented here.

## 0.1.1 - 2026-09-10

### Added

- Audited curation from precomputed, text-only probe predictions.
- Exact probe coverage and duplicate-ID validation.
- Unicode-aware answer normalization and reusable curation summaries.
- Atomic JSONL and audit-file writes.
- `CITATION.cff` and continuous integration checks.

### Changed

- Expanded the package API with `TextOnlyProbe`, `curate_dataset`,
  `is_text_only_answerable`, and `normalize_answer`.
- Kept the 0.1.0 probe API and CLI mode available for compatibility.
- Clarified that training and paper evaluation runners are not released.
- Hardened the PyPI release script for Python 3.9 and arbitrary working
  directories.

### Fixed

- The standalone filtering script now propagates CLI failures as non-zero
  exit codes.
- Malformed input no longer replaces an existing filtered output.
- Release metadata, repository links, and citation keys now identify the
  2026 preprint and package version consistently.

## 0.1.0 - 2026-08-24

- Published the first production filtering pipeline and package release.
