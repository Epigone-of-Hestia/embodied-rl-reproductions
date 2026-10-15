#!/usr/bin/env bash
# Only a cloud task-local downloader; the user's desktop is a network relay only.
set -Eeuo pipefail
ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
DEPLOY="$ROOT/runtime/deploy_new_instance_20261014"
MODEL_ENV="$ROOT/runtime/model-download-env"
[[ -n "${MODEL_PROXY_URL:-}" ]] || { echo 'Explicit approved model relay required'; exit 2; }
export http_proxy="$MODEL_PROXY_URL" https_proxy="$MODEL_PROXY_URL"
export NO_PROXY="mirrors.aliyun.com" no_proxy="mirrors.aliyun.com"
export PIP_INDEX_URL=https://mirrors.aliyun.com/pypi/simple
if [[ ! -x "$MODEL_ENV/bin/python" ]]; then
  /root/autodl-tmp/conda-envs/physgaussian/bin/python -m venv "$MODEL_ENV"
fi
"$MODEL_ENV/bin/python" -m pip install --no-deps gdown==5.2.0 beautifulsoup4==4.15.0 certifi==2026.7.22 charset-normalizer==3.5.2 filelock==3.19.1 idna==3.20 PySocks==1.7.1 requests==2.32.5 soupsieve==2.8.4 tqdm==4.66.1 typing_extensions==4.16.0 urllib3==2.6.3
"$MODEL_ENV/bin/python" -m pip check
timeout 600 "$MODEL_ENV/bin/python" "$ROOT/scripts/fetch_model.py" --download --transport cloud-ssh-relay
"$MODEL_ENV/bin/python" -c 'import json,sys; from pathlib import Path; p=Path(sys.argv[1]); sys.path.insert(0,str(p/"scripts")); from fetch_model import verify_existing_assets; assert verify_existing_assets(p/"runtime/assets",json.loads((p/"results/cloud_20261014/assets/asset_manifest.json").read_text()))' "$ROOT"
echo 'RELAY_MODEL_IDENTITY_VERIFIED_CLOUD_ONLY'
