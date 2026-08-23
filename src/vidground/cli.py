"""Command-line interface for streaming and validating JSONL datasets."""
import argparse
import json
import sys
from pathlib import Path
from typing import Optional, Sequence
from .filter import AnswerMentionProbe, ConservativeProbe, Example, is_visually_grounded

def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--probe", choices=("conservative", "answer-mention"), default="conservative")
    parser.add_argument("--overwrite", action="store_true")
    args = parser.parse_args(argv)
    if args.output.exists() and not args.overwrite:
        print(f"error: output exists: {args.output}; use --overwrite", file=sys.stderr)
        return 2
    probe = ConservativeProbe() if args.probe == "conservative" else AnswerMentionProbe()
    total = kept = 0
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.input.open(encoding="utf-8") as source, args.output.open("w", encoding="utf-8") as target:
        for line_number, line in enumerate(source, 1):
            if not line.strip():
                continue
            try:
                example = Example.from_mapping(json.loads(line))
            except (json.JSONDecodeError, TypeError, ValueError) as exc:
                print(f"error: invalid record at line {line_number}: {exc}", file=sys.stderr)
                return 2
            total += 1
            if is_visually_grounded(example, probe):
                target.write(json.dumps(example.to_mapping(), ensure_ascii=False) + "\n")
                kept += 1
    print(f"kept {kept}/{total} ({kept / max(total, 1):.1%}) visually grounded examples")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
