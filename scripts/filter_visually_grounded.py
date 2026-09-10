#!/usr/bin/env python3
"""CLI entry point: filter a JSONL dataset down to visually grounded examples."""

from vidground.cli import main as cli_main


def main() -> int:
    return cli_main()


if __name__ == "__main__":
    raise SystemExit(main())
