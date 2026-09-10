"""Command-line interface for validating and filtering JSONL datasets."""

from __future__ import annotations

import argparse
import json
import os
import sys
import tempfile
from collections.abc import Iterator, Sequence
from pathlib import Path
from typing import Any

from .filter import (
    AnswerMentionProbe,
    ConservativeProbe,
    CurationError,
    CurationSummary,
    Example,
    TextOnlyProbe,
    is_visually_grounded,
)


def _read_jsonl(path: Path) -> Iterator[tuple[int, dict[str, Any]]]:
    with path.open(encoding="utf-8") as source:
        for line_number, line in enumerate(source, 1):
            if not line.strip():
                continue
            try:
                row = json.loads(line)
            except json.JSONDecodeError as exc:
                raise CurationError(f"{path}:{line_number}: invalid JSON: {exc.msg}") from exc
            if not isinstance(row, dict):
                raise CurationError(f"{path}:{line_number}: expected a JSON object.")
            yield line_number, row


def _read_probes(path: Path) -> dict[str, TextOnlyProbe]:
    probes: dict[str, TextOnlyProbe] = {}
    for line_number, row in _read_jsonl(path):
        try:
            probe = TextOnlyProbe(
                id=row.get("id"),
                predictions=row.get("predictions"),
            )
        except (CurationError, TypeError) as exc:
            raise CurationError(f"{path}:{line_number}: {exc}") from exc
        if probe.id in probes:
            raise CurationError(f"{path}:{line_number}: duplicate probe id: {probe.id}")
        probes[probe.id] = probe
    return probes


def _temporary_path(path: Path) -> tuple[int, Path]:
    descriptor, temporary_name = tempfile.mkstemp(
        dir=str(path.parent),
        prefix=f".{path.name}.",
        suffix=".tmp",
    )
    return descriptor, Path(temporary_name)


def _remove_if_present(path: Path | None) -> None:
    if path is not None:
        try:
            path.unlink()
        except FileNotFoundError:
            pass


def _same_path(left: Path, right: Path) -> bool:
    return left.resolve() == right.resolve()


def _run(args: argparse.Namespace) -> int:
    input_path = args.input.resolve()
    output_path = args.output.resolve()
    audit_path = args.audit_output.resolve() if args.audit_output else None
    probe_path = args.text_only_probes.resolve() if args.text_only_probes else None

    if _same_path(input_path, output_path):
        raise CurationError("input and output paths must be different.")
    if probe_path is not None and _same_path(input_path, probe_path):
        raise CurationError("input and text-only probe paths must be different.")
    if audit_path is not None and (
        _same_path(audit_path, input_path)
        or _same_path(audit_path, output_path)
        or (probe_path is not None and _same_path(audit_path, probe_path))
    ):
        raise CurationError("audit output path must be different from all input/output paths.")
    if probe_path is not None and args.probe is not None:
        raise CurationError("use either --text-only-probes or --probe, not both.")
    if probe_path is not None and audit_path is None:
        raise CurationError("--audit-output is required when --text-only-probes is used.")
    if probe_path is None and audit_path is not None:
        raise CurationError("--audit-output requires --text-only-probes.")
    if output_path.exists() and not args.overwrite:
        raise CurationError(f"output exists: {output_path}; use --overwrite")
    if audit_path is not None and audit_path.exists() and not args.overwrite:
        raise CurationError(f"audit output exists: {audit_path}; use --overwrite")

    probes = _read_probes(probe_path) if probe_path is not None else None
    legacy_probe = (
        ConservativeProbe()
        if args.probe in (None, "conservative")
        else AnswerMentionProbe()
    )
    seen_ids: set[str] = set()
    missing_ids: set[str] = set()
    total = 0
    kept = 0
    total_probe_predictions = 0
    output_temporary: Path | None = None
    audit_temporary: Path | None = None

    output_path.parent.mkdir(parents=True, exist_ok=True)
    if audit_path is not None:
        audit_path.parent.mkdir(parents=True, exist_ok=True)

    try:
        output_descriptor, output_temporary = _temporary_path(output_path)
        with os.fdopen(output_descriptor, "w", encoding="utf-8") as target:
            for line_number, row in _read_jsonl(input_path):
                try:
                    example = Example.from_mapping(row)
                except (CurationError, TypeError) as exc:
                    raise CurationError(f"{input_path}:{line_number}: {exc}") from exc
                if example.id in seen_ids:
                    raise CurationError(
                        f"{input_path}:{line_number}: duplicate example id: {example.id}"
                    )
                seen_ids.add(example.id)
                total += 1

                if probes is None:
                    should_keep = is_visually_grounded(example, legacy_probe)
                else:
                    probe = probes.get(example.id)
                    if probe is None:
                        missing_ids.add(example.id)
                        should_keep = False
                    else:
                        total_probe_predictions += len(probe.predictions)
                        should_keep = is_visually_grounded(example, probe)

                if should_keep:
                    target.write(json.dumps(row, ensure_ascii=False) + "\n")
                    kept += 1

        if probes is not None:
            unexpected_ids = sorted(set(probes) - seen_ids)
            if missing_ids:
                raise CurationError(
                    "missing text-only probes for: " + ", ".join(sorted(missing_ids))
                )
            if unexpected_ids:
                raise CurationError(
                    "text-only probes have no input example: " + ", ".join(unexpected_ids)
                )

            summary = CurationSummary(
                total_examples=total,
                retained_visually_grounded=kept,
                removed_text_only_answerable=total - kept,
                total_probe_predictions=total_probe_predictions,
            )
            audit_descriptor, audit_temporary = _temporary_path(audit_path)
            with os.fdopen(audit_descriptor, "w", encoding="utf-8") as audit_file:
                json.dump(
                    summary.as_dict(),
                    audit_file,
                    ensure_ascii=False,
                    indent=2,
                    sort_keys=True,
                )
                audit_file.write("\n")
            os.replace(audit_temporary, audit_path)
            audit_temporary = None

        os.replace(output_temporary, output_path)
        output_temporary = None
    finally:
        _remove_if_present(output_temporary)
        _remove_if_present(audit_temporary)

    if probes is None:
        print(f"kept {kept}/{total} ({kept / max(total, 1):.1%}) visually grounded examples")
    else:
        print(
            f"retained {kept}/{total} visually grounded examples; "
            f"removed {total - kept} text-only answerable examples"
        )
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True, help="Input QA JSONL file.")
    parser.add_argument(
        "--text-only-probes",
        type=Path,
        help="JSONL with one {id, predictions} record per input example, generated without visual input.",
    )
    parser.add_argument("--output", type=Path, required=True, help="Filtered JSONL output path.")
    parser.add_argument(
        "--audit-output",
        type=Path,
        help="JSON summary path; required with --text-only-probes.",
    )
    parser.add_argument(
        "--probe",
        choices=("conservative", "answer-mention"),
        help="Legacy 0.1.0 compatibility probe when --text-only-probes is omitted.",
    )
    parser.add_argument(
        "--overwrite",
        action="store_true",
        help="Replace an existing output or audit file.",
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        return _run(args)
    except (CurationError, OSError, TypeError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
