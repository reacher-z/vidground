#!/usr/bin/env bash
# Generic RL post-training entry point. The actual trainer remains injectable
# because different projects use verl, TRL, or OpenRLHF.

set -euo pipefail

DATA=${DATA:-data/filtered/train.vidground.jsonl}
OUTPUT_DIR=${OUTPUT_DIR:-checkpoints/vidground-rl}
TRAINER=${TRAINER:-python -m torch.distributed.run}
NPROC_PER_NODE=${NPROC_PER_NODE:-1}
DRY_RUN=${DRY_RUN:-0}

if [[ ! -f "${DATA}" ]]; then
  echo "[vidground] error: training data not found: ${DATA}" >&2
  exit 1
fi

mkdir -p "${OUTPUT_DIR}"

# Override TRAINER with the complete trainer command, for example:
# TRAINER='python train.py' EXTRA_ARGS='--model ... --epochs 1' bash ...
read -r -a TRAINER_CMD <<< "${TRAINER}"
CMD=("${TRAINER_CMD[@]}" "--nproc_per_node=${NPROC_PER_NODE}" "${TRAIN_SCRIPT:-train.py}" \
  "--data" "${DATA}" "--output_dir" "${OUTPUT_DIR}")
if [[ -n "${EXTRA_ARGS:-}" ]]; then
  read -r -a EXTRA <<< "${EXTRA_ARGS}"
  CMD+=("${EXTRA[@]}")
fi

echo "[vidground] data:        ${DATA}"
echo "[vidground] output dir:  ${OUTPUT_DIR}"
printf '[vidground] command:'
printf ' %q' "${CMD[@]}"
printf '\n'

if [[ "${DRY_RUN}" == "1" ]]; then
  exit 0
fi
exec "${CMD[@]}"
