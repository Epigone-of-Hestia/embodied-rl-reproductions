#!/usr/bin/env bash
set -Eeuo pipefail
ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
ENV_PREFIX="${PHYSGAUSS_ENV_PREFIX:-/root/autodl-tmp/conda-envs/physgaussian}"
if [[ ! -x "$ENV_PREFIX/bin/python" ]]; then
  echo 'Preserved independent environment not found. Stop; do not install into base.' >&2
  exit 2
fi
source /root/miniconda3/etc/profile.d/conda.sh
conda activate "$ENV_PREFIX"
mkdir -p "$ROOT/runtime"
python "$ROOT/scripts/make_manifest.py" --verify
python "$ROOT/scripts/preflight.py" --gpu --output "$ROOT/runtime/pipeline_preflight.json"
if [[ ! -d "$ROOT/runtime/PhysGaussian" ]]; then
  bash "$ROOT/scripts/fetch_source.sh"
else
  python "$ROOT/scripts/check_source.py" "$ROOT/runtime/PhysGaussian"
fi
if [[ ! -f "$ROOT/runtime/assets/asset_manifest.json" ]]; then
  echo 'Official model/asset manifest missing. Restore verified official ZIP; do not start GPU measurements yet.' >&2
  exit 3
fi
cd "$ROOT"
python -m unittest discover -s tests -v
echo 'Cloud preparation checked. Next: pilot -> analyze -> formal/trace. This script NEVER shuts down.'
