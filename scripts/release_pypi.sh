#!/usr/bin/env bash
set -euo pipefail

VERSION=$(python3 -c 'import tomllib; print(tomllib.load(open("pyproject.toml", "rb"))["project"]["version"])')
DIST_DIR=$(mktemp -d)
trap 'rm -rf "$DIST_DIR"' EXIT

if [[ -z "${TWINE_PASSWORD:-}" && -z "${TWINE_TOKEN:-}" ]]; then
  echo "error: set TWINE_PASSWORD or TWINE_TOKEN before publishing" >&2
  exit 1
fi

if [[ -z "${TWINE_USERNAME:-}" ]]; then
  export TWINE_USERNAME=__token__
fi

python3 -m build --outdir "$DIST_DIR"
python3 -m twine check "$DIST_DIR"/*
echo "[vidground] publishing version ${VERSION}"
python3 -m twine upload "$DIST_DIR"/*
