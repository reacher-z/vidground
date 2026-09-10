#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
REPOSITORY_ROOT=$(cd -- "${SCRIPT_DIR}/.." && pwd)
PYTHON=${PYTHON:-python3}
DIST_DIR=$(mktemp -d)
trap 'rm -rf "$DIST_DIR"' EXIT

cd "${REPOSITORY_ROOT}"

VERSION=$("${PYTHON}" - <<'PY'
try:
    import tomllib
except ModuleNotFoundError:
    import tomli as tomllib

with open("pyproject.toml", "rb") as handle:
    print(tomllib.load(handle)["project"]["version"])
PY
)

"${PYTHON}" -m build --outdir "$DIST_DIR"
shopt -s nullglob
ARTIFACTS=("${DIST_DIR}"/*)
if (( ${#ARTIFACTS[@]} == 0 )); then
  echo "error: build produced no distribution artifacts" >&2
  exit 1
fi
"${PYTHON}" -m twine check "${ARTIFACTS[@]}"

if [[ "${DRY_RUN:-0}" == "1" ]]; then
  echo "[vidground] dry run for version ${VERSION}; upload skipped"
  exit 0
fi

if [[ -z "${TWINE_PASSWORD:-}" && -n "${TWINE_TOKEN:-}" ]]; then
  export TWINE_PASSWORD="${TWINE_TOKEN}"
fi
if [[ -z "${TWINE_PASSWORD:-}" ]]; then
  echo "error: set TWINE_PASSWORD or TWINE_TOKEN before publishing" >&2
  exit 1
fi

if [[ -z "${TWINE_USERNAME:-}" ]]; then
  export TWINE_USERNAME=__token__
fi

echo "[vidground] publishing version ${VERSION} (${#ARTIFACTS[@]} artifact(s))"
"${PYTHON}" -m twine upload "${ARTIFACTS[@]}"
