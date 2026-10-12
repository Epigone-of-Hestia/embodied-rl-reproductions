"""CPU mode is stdlib-only. GPU mode must run inside the cloud project env."""
import argparse
import importlib.metadata
import json
import platform
from pathlib import Path
import shutil
import subprocess
import sys
from datetime import datetime, timezone


def command(argv):
    try:
        proc = subprocess.run(argv, capture_output=True, text=True, timeout=30)
        return {'exit': proc.returncode, 'stdout': proc.stdout, 'stderr': proc.stderr}
    except (OSError, subprocess.TimeoutExpired) as exc:
        return {'exit': None, 'error': str(exc)}


def collect(gpu=False):
    result = {'utc': datetime.now(timezone.utc).isoformat(), 'python': platform.python_version(),
              'os': platform.system(), 'architecture': platform.machine(),
              'scope': 'GPU_ENVIRONMENT' if gpu else 'CPU_PREPARATION_ONLY', 'errors': []}
    result['disk_free_bytes'] = shutil.disk_usage(Path.cwd()).free
    if not gpu:
        result['status'] = 'CPU_ONLY_GPU_NOT_TESTED'
        return result
    result['nvidia_smi'] = command(['nvidia-smi', '--query-gpu=name,driver_version,memory.total,memory.free', '--format=csv'])
    result['nvcc'] = command(['nvcc', '--version'])
    result['compiler'] = command(['g++', '--version'])
    expected = {'torch': '2.0.0', 'torchvision': '0.15.1', 'warp-lang': '0.10.1', 'taichi': '1.5.0', 'numpy': '1.24.1'}
    result['packages'] = {}
    if sys.version_info[:2] != (3, 9):
        result['errors'].append('Expected Python 3.9 project environment')
    for package, version in expected.items():
        try:
            actual = importlib.metadata.version(package)
            result['packages'][package] = actual
            if actual.split('+')[0] != version:
                result['errors'].append(f'{package}: expected {version}, got {actual}')
        except importlib.metadata.PackageNotFoundError:
            result['errors'].append(f'Missing {package}')
    if 'release 11.8' not in result['nvcc'].get('stdout', ''):
        result['errors'].append('nvcc 11.8 unavailable')
    try:
        import torch
        import warp as wp
        import taichi as ti
        import diff_gaussian_rasterization
        import simple_knn._C
        result['torch_cuda'] = torch.version.cuda
        if torch.version.cuda != '11.8' or not torch.cuda.is_available():
            raise RuntimeError('Torch cu118 with available GPU required')
        result['gpu_name'] = torch.cuda.get_device_name(0)
        result['compute_capability'] = list(torch.cuda.get_device_capability(0))
        x = torch.tensor([1., 2.], device='cuda')
        assert float((x * x).sum().cpu()) == 5.
        wp.init()
        if not wp.is_cuda_available():
            raise RuntimeError('Warp CUDA unavailable')
        # Only a small preflight allocation, not a simulation memory setting.
        ti.init(arch=ti.cuda, device_memory_GB=0.25, enable_fallback=False)
        result['cudnn'] = torch.backends.cudnn.version()
        result['torch_peak_allocated_bytes'] = torch.cuda.max_memory_allocated()
    except Exception as exc:
        result['errors'].append(f'{type(exc).__name__}: {exc}')
    result['status'] = 'FAIL' if result['errors'] else 'PASS_ENV_ONLY_NOT_MODEL'
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--gpu', action='store_true')
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    report = collect(args.gpu)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2), encoding='utf-8')
    print(json.dumps(report, indent=2))
    sys.exit(1 if report['errors'] else 0)

