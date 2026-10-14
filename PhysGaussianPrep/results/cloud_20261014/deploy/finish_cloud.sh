#!/usr/bin/env bash
# RTX 2080 Ti deployment continuation. Credentials are never stored here.
set -Eeuo pipefail
cd /root/autodl-tmp/PhysGaussianPrep
export CONDA_ENVS_PATH=/root/autodl-tmp/conda-envs
export CONDA_PKGS_DIRS=/root/autodl-tmp/conda-pkgs
export PIP_CACHE_DIR=/root/autodl-tmp/pip-cache
export TMPDIR=/root/autodl-tmp/PhysGaussianPrep/runtime/tmp
export TORCH_CUDA_ARCH_LIST=7.5
export MAX_JOBS=2
source /root/miniconda3/etc/profile.d/conda.sh
conda activate /root/autodl-tmp/conda-envs/physgaussian
python scripts/check_source.py runtime/PhysGaussian
python -m pip check
python -m pip install --no-build-isolation -e runtime/PhysGaussian/gaussian-splatting/submodules/diff-gaussian-rasterization
python -m pip install --no-build-isolation -e runtime/PhysGaussian/gaussian-splatting/submodules/simple-knn
mkdir -p runtime/environment
python -m pip freeze --all > runtime/environment/pip-freeze.txt
conda list --explicit > runtime/environment/conda-explicit.txt
python scripts/preflight.py --gpu --output runtime/environment/preflight.json
python -m unittest discover -s tests -v
if [[ ! -f runtime/assets/asset_manifest.json ]]; then
  python scripts/fetch_model.py --download
fi
python scripts/run_cloud.py --mode smoke --frames 3 --run-id smoke-2080ti-001 --taichi-gb 4
printf 'DEPLOY_AND_SMOKE_COMPLETED\n'
