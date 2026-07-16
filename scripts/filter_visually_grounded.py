#!/usr/bin/env python3
"""Curate a JSONL QA dataset from complete, precomputed text-only probes."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

from vidground.filter import CurationError, Example, TextOnlyProbe, curate_dataset


def _read_jsonl(path: Path) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    with path.open(encoding="utf-8") as handle:
        for line_number, line in enumerate(handle, start=1):
            if not line.strip():
                continue
            try:
                row = json.loads(line)
            except json.JSONDecodeError as error:
                raise CurationError(f"{path}:{line_number}: invalid JSON: {error.msg}") from error
            if not isinstance(row, dict):
                raise CurationError(f"{path}:{line_number}: expected a JSON object.")
            rows.append(row)
    return rows


def _example_from_row(row: dict[str, Any], index: int) -> Example:
    options = row.get("options", [])
    if not isinstance(options, list):
        raise CurationError(f"input row {index}: options must be a JSON list.")
    return Example(
        id=row.get("id"),
        question=row.get("question"),
        options=tuple(options),
        answer=row.get("answer"),
    )


def _probe_from_row(row: dict[str, Any], index: int) -> TextOnlyProbe:
    predictions = row.get("predictions")
    if not isinstance(predictions, list):
        raise CurationError(f"probe row {index}: predictions must be a JSON list.")
    return TextOnlyProbe(id=row.get("id"), predictions=tuple(predictions))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True, help="Input QA JSONL file.")
    parser.add_argument(
        "--text-only-probes",
        type=Path,
        required=True,
        help="JSONL with one {id, predictions} record per input example, generated without visual input.",
    )
    parser.add_argument("--output", type=Path, required=True, help="Filtered JSONL output path.")
    parser.add_argument(
        "--audit-output",
        type=Path,
        required=True,
        help="JSON summary of coverage and retained/removed counts.",
    )
    args = parser.parse_args()

    try:
        raw_examples = _read_jsonl(args.input)
        raw_probes = _read_jsonl(args.text_only_probes)
        examples = [_example_from_row(row, index) for index, row in enumerate(raw_examples, start=1)]
        probes = [_probe_from_row(row, index) for index, row in enumerate(raw_probes, start=1)]
        retained, summary = curate_dataset(examples, probes)
    except (CurationError, OSError) as error:
        parser.error(str(error))

    retained_ids = {example.id for example in retained}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("w", encoding="utf-8") as handle:
        for row in raw_examples:
            if row["id"] in retained_ids:
                handle.write(json.dumps(row, ensure_ascii=False) + "\n")
    args.audit_output.parent.mkdir(parents=True, exist_ok=True)
    args.audit_output.write_text(
        json.dumps(summary.as_dict(), indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    print(
        "retained "
        f"{summary.retained_visually_grounded}/{summary.total_examples} "
        "visually grounded examples; "
        f"removed {summary.removed_text_only_answerable} text-only answerable examples"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
