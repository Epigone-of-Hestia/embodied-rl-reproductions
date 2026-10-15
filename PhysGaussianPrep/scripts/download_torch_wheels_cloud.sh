#!/usr/bin/env bash
# Download only into cloud storage, pip verifies hashes from the official index.
set -u
ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
DEPLOY="$ROOT/runtime/deploy_new_instance_20261014"
MODEL_ENV="$ROOT/runtime/model-download-env"
export PIP_CACHE_DIR="$ROOT/runtime/wheel-cache" TMPDIR="$ROOT/runtime/wheel-tmp"
mkdir -p "$PIP_CACHE_DIR" "$TMPDIR" "$ROOT/runtime/torch-wheels"
if [[ -n "${WHEEL_PROXY_URL:-}" ]]; then export http_proxy="$WHEEL_PROXY_URL" https_proxy="$WHEEL_PROXY_URL"; fi
"$MODEL_ENV/bin/python" -m pip download --no-deps --only-binary=:all: --dest "$ROOT/runtime/torch-wheels" torch==2.0.0+cu118 torchvision==0.15.1+cu118 --index-url https://download.pytorch.org/whl/cu118
rc=$?
if [[ "$rc" == 0 ]]; then sha256sum "$ROOT/runtime/torch-wheels"/*.whl > "$DEPLOY/torch-wheel-sha256.txt"; fi
echo "$rc" > "$DEPLOY/torch_wheels.exit"
exit "$rc"
