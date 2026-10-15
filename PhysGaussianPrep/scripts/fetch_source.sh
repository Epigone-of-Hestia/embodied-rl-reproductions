#!/usr/bin/env bash
set -Eeuo pipefail
ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
DEST="$ROOT/runtime/PhysGaussian"
mkdir -p "$ROOT/runtime"
if [[ -e "$DEST" ]]; then
  echo 'Destination exists. Inspect it; this script never overwrites a checkout.' >&2
  exit 2
fi
git init "$DEST"
git -C "$DEST" remote add origin https://github.com/XPandora/PhysGaussian.git
git -c http.version=HTTP/1.1 -C "$DEST" fetch --depth 1 origin 8339ed6aa2cd5d50e1001a254a3d95aea678a956
git -C "$DEST" checkout --detach 8339ed6aa2cd5d50e1001a254a3d95aea678a956
git -c http.version=HTTP/1.1 -C "$DEST" submodule update --init --depth 1 gaussian-splatting
# Only required compute submodules; the optional SIBR viewer is not used.
git -c http.version=HTTP/1.1 -C "$DEST/gaussian-splatting" submodule update --init --recursive --depth 1 submodules/diff-gaussian-rasterization submodules/simple-knn
python "$ROOT/scripts/check_source.py" "$DEST"

