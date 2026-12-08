#!/usr/bin/env bash
# Run in the dora Conda environment. Resume preserves completed inference.
set -euo pipefail
experiment_dir="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
cd -- "$experiment_dir/../.."
export MPLCONFIGDIR="${MPLCONFIGDIR:-/tmp/dora-mpl}"
export OMP_NUM_THREADS="${OMP_NUM_THREADS:-4}"
export MKL_NUM_THREADS="${MKL_NUM_THREADS:-4}"
experiment_python="${DORA_PYTHON:-python}"
export DORA_PYTHON="$experiment_python"
bash dora/experiments/t1_opencode_go/run_t1_opencode_if.sh \
  --question-ids shimen_china_00000001__gvlm_cd_gvlm_cd_result_v1_executed__r008_task0 \
  --run-name "$(basename -- "$experiment_dir")" --resume "$@"
"$experiment_python" scripts/evaluate.py --run "$experiment_dir"
"$experiment_python" "$experiment_dir/visualize_example.py"
