#!/usr/bin/env bash
# New-instance deployment only; never run on the local PC or an existing env.
set -Eeuo pipefail
ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
ENV_PREFIX="/root/autodl-tmp/conda-envs/physgaussian"
DEPLOY="$ROOT/runtime/deploy_new_instance_20261014"
MODE="${1:-fresh}"
[[ "$MODE" == fresh || "$MODE" == resume ]] || { echo 'Use fresh or resume'; exit 2; }
mkdir -p "$DEPLOY"
if [[ "$MODE" == fresh ]]; then
  [[ ! -e "$ENV_PREFIX" ]] || { echo 'Existing environment refused; inspect before retry.' >&2; exit 2; }
else
  [[ -x "$ENV_PREFIX/bin/python" ]] || { echo 'Expected partial independent environment absent'; exit 2; }
fi
source /root/miniconda3/etc/profile.d/conda.sh
if [[ -f /etc/network_turbo ]]; then source /etc/network_turbo >/dev/null 2>&1; fi
export MAX_JOBS=2 TORCH_CUDA_ARCH_LIST=7.5 PIP_INDEX_URL=https://mirrors.aliyun.com/pypi/simple
export NO_PROXY="${NO_PROXY:-},mirrors.aliyun.com,mirrors.tuna.tsinghua.edu.cn"
export no_proxy="$NO_PROXY"
if [[ "$MODE" == fresh ]]; then
  conda create --prefix "$ENV_PREFIX" --file "$ROOT/results/cloud_20261014/environment/conda-explicit.txt" -y
fi
conda activate "$ENV_PREFIX"
python -c 'import sys; assert sys.version_info[:2] == (3,9)'
python -m pip install pip==24.0 setuptools==68.0.0 wheel==0.43.0
python -c 'from pathlib import Path; import sys; src=Path(sys.argv[1]); dst=Path(sys.argv[2]); lines=[x for x in src.read_text().splitlines() if x and not x.startswith(("-e ","torch==","torchvision=="))]; dst.write_text("\n".join(lines)+"\n")' "$ROOT/results/cloud_20261014/environment/pip-freeze.txt" "$DEPLOY/frozen-python-requirements.txt"
python -m pip install --no-deps -r "$DEPLOY/frozen-python-requirements.txt"
# Independent, bounded cloud download while the large torch wheel installs.
(
  set +e
  if [[ -n "${MODEL_PROXY_URL:-}" ]]; then export https_proxy="$MODEL_PROXY_URL" http_proxy="$MODEL_PROXY_URL"; fi
  timeout 420 python "$ROOT/scripts/fetch_model.py" --download
  rc=$?
  echo "$rc" > "$DEPLOY/model_download.exit"
  exit "$rc"
) > "$DEPLOY/model_download.log" 2>&1 &
MODEL_PID=$!
echo "$MODEL_PID" > "$DEPLOY/model_download.pid"
python -m pip install --no-deps torch==2.0.0+cu118 torchvision==0.15.1+cu118 --index-url https://download.pytorch.org/whl/cu118
if [[ ! -d "$ROOT/runtime/PhysGaussian" ]]; then bash "$ROOT/scripts/fetch_source.sh"; fi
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
set +e
wait "$MODEL_PID"
MODEL_RC=$?
set -e
if [[ "$MODEL_RC" != 0 ]]; then echo 'Environment ready; model download failed. Inspect log; no automatic retry/cleanup/shutdown.'; exit 3; fi
python -c 'import json,sys; from pathlib import Path; p=Path(sys.argv[1]); sys.path.insert(0,str(p/"scripts")); from fetch_model import verify_existing_assets; assert verify_existing_assets(p/"runtime/assets",json.loads((p/"results/cloud_20261014/assets/asset_manifest.json").read_text()))' "$ROOT"
echo 'NEW_INSTANCE_ENVIRONMENT_AND_MODEL_READY; pilot still required; no shutdown.'
