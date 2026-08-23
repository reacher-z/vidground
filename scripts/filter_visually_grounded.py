#!/usr/bin/env python
"""CLI entry point: filter a JSONL dataset down to visually grounded examples."""

from vidground.cli import main as cli_main


def main() -> None:
    cli_main()


if __name__ == "__main__":
    main()
