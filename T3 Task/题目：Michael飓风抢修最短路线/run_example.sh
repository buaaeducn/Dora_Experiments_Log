#!/usr/bin/env bash
set -euo pipefail
experiment_dir="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
cd -- "$experiment_dir/../.."
export MPLCONFIGDIR="${MPLCONFIGDIR:-/tmp/dora-mpl}"
export OMP_NUM_THREADS="${OMP_NUM_THREADS:-4}"
export MKL_NUM_THREADS="${MKL_NUM_THREADS:-4}"
export NO_ALBUMENTATIONS_UPDATE=1
experiment_python="${DORA_PYTHON:-python}"
export DORA_PYTHON="$experiment_python"
bash dora/experiments/t1_opencode_go/run_t1_opencode_if.sh --tasks t3 \
  --question-ids hurricane_michael_00000023__xbd_agent_benchv1_road_routine__r002_task0 \
  --output-dir "$experiment_dir" --run-name corrected_run --resume "$@"
"$experiment_python" "$experiment_dir/make_report.py"
"$experiment_python" scripts/evaluate.py --run "$experiment_dir/corrected_run"
