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
if [[ ! -d "$ROOT/runtime/PhysGaussian" ]]; then
  bash "$ROOT/scripts/fetch_source.sh"
else
  python "$ROOT/scripts/check_source.py" "$ROOT/runtime/PhysGaussian"
fi
# Prior installs were editable; deleting the source also deleted their .so files.
# Rebuild only the two pinned extensions, never the whole preserved environment.
command -v nvcc >/dev/null
nvcc --version | grep -q 'release 11.8' || { echo 'Need nvcc 11.8' >&2; exit 2; }
ARCH_TARGET="$(python -c 'import json,sys,torch; from pathlib import Path; assert sys.version_info[:2] == (3,9); assert torch.__version__.split("+")[0] == "2.0.0" and torch.version.cuda == "11.8"; expected=json.loads(Path(sys.argv[1]).read_text())["compiled_cc"]; actual="%d.%d" % torch.cuda.get_device_capability(); assert actual == expected, "GPU architecture changed: verify/rebuild plan before running"; print(expected)' "$ROOT/config/pipeline_plan.json")"
export TORCH_CUDA_ARCH_LIST="$ARCH_TARGET"
export MAX_JOBS="${MAX_JOBS:-2}"
BUILDLOG_DIR="$ROOT/runtime/restoration/$(date -u +%Y%m%dT%H%M%SZ)"
mkdir -p "$BUILDLOG_DIR"
for extension in diff-gaussian-rasterization simple-knn; do
  python -m pip install --no-deps --no-build-isolation -e "$ROOT/runtime/PhysGaussian/gaussian-splatting/submodules/$extension" 2>&1 | tee "$BUILDLOG_DIR/$extension.log"
done
python "$ROOT/scripts/preflight.py" --gpu --output "$BUILDLOG_DIR/pipeline_preflight.json"
if [[ ! -f "$ROOT/runtime/assets/asset_manifest.json" ]]; then
  echo 'Official model/asset manifest missing. Download on cloud with fetch_model.py --download; do not start GPU measurements yet.' >&2
  exit 3
fi
cd "$ROOT"
python -m unittest discover -s tests -v
echo 'Cloud preparation checked. Next: pilot -> analyze -> formal/trace. This script NEVER shuts down.'
