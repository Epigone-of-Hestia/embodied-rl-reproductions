"""Allowlisted environment provenance only; never dump credentials/environment."""
from datetime import datetime, timezone
import hashlib
from importlib.metadata import version
import json
import os
from pathlib import Path
import platform
import subprocess
import sys

ROOT=Path(__file__).resolve().parents[1]


def command(args):
    proc=subprocess.run(args,capture_output=True,text=True)
    return {'command':args,'returncode':proc.returncode,'stdout':proc.stdout,'stderr':proc.stderr}


def main():
    report={'utc_time':datetime.now(timezone.utc).isoformat(),'python':sys.version,'platform':platform.platform(),
            'packages':{name:version(name) for name in ['torch','torchvision','warp-lang','taichi','numpy']},
            'allowlisted_execution_environment':{name:os.getenv(name) for name in ['OMP_NUM_THREADS','MAX_JOBS','CUDA_HOME']},
            'source':command([sys.executable,str(ROOT/'scripts/check_source.py'),str(ROOT/'runtime/PhysGaussian')]),
            'gpu_observation':command(['nvidia-smi','--query-gpu=name,uuid,driver_version,memory.total,pstate,clocks.sm,clocks.mem,power.limit,temperature.gpu','--format=csv']),
            'nvcc':command(['/usr/local/cuda-11.8/bin/nvcc','--version']),
            'cpu':command(['lscpu']),
            'execution_notes':[
                'No model downloaded locally; existing frozen cloud asset bytes reverified True before this capture.',
                'Common seed42, Taichi4GiB resource shim; bare has exact official statements and no frame/state hooks, not an untouched launcher.',
                'Fresh processes, caches retained. Single experimental GPU queue. System Jupyter/TensorBoard present, no other compute process observed initially.',
                'Frame window excludes frame-budget reduction, JSON serialization and snapshots; external process timer includes them.',
                'P2G input fixed bytewise within each captured state/process; late cross-process trajectory states may differ.',
                'Raster resolution scaling preserves FOV/pose/projection; unused camera placeholder allocation remains 800x800.',
                'Power operations NONE. No automatic shutdown/reboot/release or cloud input/raw cleanup.',
                'Waiting controller43292 replaced by45804 before any GPU child to tolerate partial upstream JSON reads; old status historical, not an active experiment.'
            ]}
    report['scripts']={str(f.relative_to(ROOT)):hashlib.sha256(f.read_bytes()).hexdigest() for f in (ROOT/'scripts').glob('*.py') if 'followup' in f.name}
    report['asset_manifest_sha256']=hashlib.sha256((ROOT/'runtime/assets/asset_manifest.json').read_bytes()).hexdigest()
    file=ROOT/'runtime/followup_20261015/provenance.json'
    file.write_text(json.dumps(report,indent=2))
    print(file)


if __name__=='__main__':main()
