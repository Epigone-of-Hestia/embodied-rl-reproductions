#!/usr/bin/env bash
# Run only on the GPU server. No driver installation, global upgrade or sudo.
set -Eeuo pipefail
ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
command -v conda >/dev/null
command -v nvcc >/dev/null
nvcc --version | grep -q 'release 11.8' || { echo 'Need nvcc 11.8, not just a CUDA-enabled torch wheel.' >&2; exit 2; }
command -v g++ >/dev/null
eval "$(conda shell.bash hook)"
# Refuse an existing environment; never silently update user environments.
if conda env list --json | python -c 'import json,sys,pathlib; sys.exit(0 if any(pathlib.Path(p).name=="physgaussian" for p in json.load(sys.stdin)["envs"]) else 1)'; then
  echo 'physgaussian already exists: inspect and use it manually, or choose another fresh environment.' >&2
  exit 2
fi
python "$ROOT/scripts/check_source.py" "$ROOT/runtime/PhysGaussian"
conda create -n physgaussian python=3.9 pip=24.0 -y
conda activate physgaussian
export MAX_JOBS="${MAX_JOBS:-2}"
export TORCH_CUDA_ARCH_LIST="${TORCH_CUDA_ARCH_LIST:-8.6}"
python -m pip install setuptools==68.0.0 wheel==0.43.0 ninja==1.11.1.1
python -m pip install torch==2.0.0 torchvision==0.15.1 --index-url https://download.pytorch.org/whl/cu118
python -m pip install -r "$ROOT/runtime/PhysGaussian/requirements.txt" gdown==5.2.0
python -m pip install --no-build-isolation -e "$ROOT/runtime/PhysGaussian/gaussian-splatting/submodules/diff-gaussian-rasterization"
python -m pip install --no-build-isolation -e "$ROOT/runtime/PhysGaussian/gaussian-splatting/submodules/simple-knn"
python -m pip check
mkdir -p "$ROOT/runtime/environment"
python -m pip freeze --all > "$ROOT/runtime/environment/pip-freeze.txt"
conda list --explicit > "$ROOT/runtime/environment/conda-explicit.txt"
python "$ROOT/scripts/preflight.py" --gpu --output "$ROOT/runtime/environment/preflight.json"
echo "Activate with: conda activate physgaussian"

