#!/usr/bin/env bash
# Finish observed partial deployment; require all stage evidence, never recreate env.
set -Eeuo pipefail
ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
DEPLOY="$ROOT/runtime/deploy_new_instance_20261014"
[[ "${COMMON_PID:-}" =~ ^[0-9]+$ ]] || { echo 'Explicit observed common installer PID required'; exit 2; }
common_running() {
  local state args
  state="$(ps -p "$COMMON_PID" -o stat=)"
  args="$(ps -p "$COMMON_PID" -o args=)"
  [[ "$state" != Z* && "$args" == *frozen-python-requirements.txt* ]]
}
for ((i=0; i<360; i++)); do
  if ! common_running; then break; fi
  sleep 5
done
if common_running; then echo 'Common installer still running; stop finish stage'; exit 2; fi
source /root/miniconda3/etc/profile.d/conda.sh
conda activate /root/autodl-tmp/conda-envs/physgaussian
export MAX_JOBS=2 TORCH_CUDA_ARCH_LIST=7.5
export PIP_INDEX_URL=https://mirrors.aliyun.com/pypi/simple
export NO_PROXY=mirrors.aliyun.com no_proxy=mirrors.aliyun.com
python -c 'from pathlib import Path; from importlib.metadata import version; import sys; pairs=[line.split("==",1) for line in Path(sys.argv[1]).read_text().splitlines() if line]; wrong=[(n,v,version(n)) for n,v in pairs if version(n)!=v]; assert not wrong, wrong' "$DEPLOY/frozen-python-requirements.txt"
for ((i=0; i<420; i++)); do
  [[ -f "$DEPLOY/torch_wheels.exit" ]] && break
  sleep 5
done
[[ -f "$DEPLOY/torch_wheels.exit" && "$(<"$DEPLOY/torch_wheels.exit")" == 0 ]] || { echo 'Verified wheel download incomplete/failed'; exit 3; }
python -m pip install --no-deps "$ROOT/runtime/torch-wheels/torch-2.0.0+cu118-cp39-cp39-linux_x86_64.whl" "$ROOT/runtime/torch-wheels/torchvision-0.15.1+cu118-cp39-cp39-linux_x86_64.whl"
python "$ROOT/scripts/check_source.py" "$ROOT/runtime/PhysGaussian"
for extension in diff-gaussian-rasterization simple-knn; do
  python -m pip install --no-deps --no-build-isolation -e "$ROOT/runtime/PhysGaussian/gaussian-splatting/submodules/$extension"
done
python -m pip check
python "$ROOT/scripts/preflight.py" --gpu --output "$DEPLOY/preflight.json"
python -m pip freeze --all > "$DEPLOY/pip-freeze.txt"
conda list --explicit > "$DEPLOY/conda-explicit.txt"
cd "$ROOT"
python -m unittest discover -s tests -v > "$DEPLOY/cpu_tests.log" 2>&1
python -c 'import json,sys; from pathlib import Path; p=Path(sys.argv[1]); sys.path.insert(0,str(p/"scripts")); from fetch_model import verify_existing_assets; assert verify_existing_assets(p/"runtime/assets",json.loads((p/"results/cloud_20261014/assets/asset_manifest.json").read_text()))' "$ROOT"
echo 'ENVIRONMENT_SOURCE_AND_MODEL_VERIFIED_PILOT_REQUIRED_NO_SHUTDOWN'
