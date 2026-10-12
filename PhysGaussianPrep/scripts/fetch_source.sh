#!/usr/bin/env bash
set -Eeuo pipefail
ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
DEST="$ROOT/runtime/PhysGaussian"
mkdir -p "$ROOT/runtime"
if [[ -e "$DEST" ]]; then
  echo 'Destination exists. Inspect it; this script never overwrites a checkout.' >&2
  exit 2
fi
git clone --no-checkout https://github.com/XPandora/PhysGaussian.git "$DEST"
git -C "$DEST" checkout --detach 8339ed6aa2cd5d50e1001a254a3d95aea678a956
git -C "$DEST" submodule update --init gaussian-splatting
# Only required compute submodules; the optional SIBR viewer is not used.
git -C "$DEST/gaussian-splatting" submodule update --init --recursive submodules/diff-gaussian-rasterization submodules/simple-knn
python "$ROOT/scripts/check_source.py" "$DEST"

