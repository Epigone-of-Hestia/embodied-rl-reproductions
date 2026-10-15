#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
export PATH="/root/autodl-tmp/conda-envs/physgaussian/bin:$PATH"
export PYTHONHASHSEED=42
tag="${1:?supply unique tag}"
case "$tag" in *[!a-zA-Z0-9_-]*|'') exit 2 ;; esac
mkdir -p runtime/profiling_20261015
state="runtime/profiling_20261015/${tag}.stage"
trap 'status=$?; printf "exit=%s\n" "$status" > "runtime/profiling_20261015/${tag}.exit"' EXIT
printf 'CPU_TESTS\n' > "$state"
python -m unittest discover -s tests -v
python scripts/make_manifest.py --verify
printf 'PILOT_RUNNING\n' > "$state"
python scripts/run_pipeline_suite.py --run-id "pipeline-pilot-${tag}" --campaign pilot
python scripts/analyze_pipeline.py "runtime/runs/pipeline-pilot-${tag}"
printf 'FORMAL_RUNNING\n' > "$state"
python scripts/run_pipeline_suite.py --run-id "pipeline-formal-${tag}" --campaign formal --accepted-pilot "runtime/runs/pipeline-pilot-${tag}/analysis.json"
python scripts/analyze_pipeline.py "runtime/runs/pipeline-formal-${tag}"
printf 'LONG_TRACE_RUNNING\n' > "$state"
python scripts/run_pipeline_suite.py --run-id "pipeline-trace-${tag}" --campaign trace --accepted-pilot "runtime/runs/pipeline-pilot-${tag}/analysis.json"
python scripts/analyze_pipeline.py "runtime/runs/pipeline-trace-${tag}"
printf 'COMPLETED_REVIEW_REQUIRED_NO_SHUTDOWN\n' > "$state"
