"""Record final CPU validation separately from historical experiment evidence."""
import argparse
import ast
from datetime import datetime,timezone
import hashlib
from importlib.metadata import version,PackageNotFoundError
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

ROOT=Path(__file__).resolve().parents[1]


def main():
    p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    a.output.mkdir(parents=True,exist_ok=True)
    checks=[];identity={}
    for directory in ['scripts','src','tests']:
        for file in sorted((ROOT/directory).glob('*.py')):
            raw=file.read_bytes();ast.parse(raw,filename=str(file));identity[str(file.relative_to(ROOT))]=hashlib.sha256(raw).hexdigest()
    checks.append({'check':'all_python_ast','files':len(identity),'returncode':0})
    bash='C:/Program Files/Git/bin/bash.exe' if os.name=='nt' else shutil.which('bash')
    for file in sorted((ROOT/'scripts').glob('*.sh')):
        proc=subprocess.run([bash,'-n',file.as_posix()],capture_output=True,text=True)
        checks.append({'check':file.name,'returncode':proc.returncode,'stderr':proc.stderr})
    proc=subprocess.run([sys.executable,'-m','unittest','discover','-s','tests','-v'],cwd=ROOT,
                        capture_output=True,text=True,encoding='utf-8',env={**os.environ,'PYTHONIOENCODING':'utf-8'})
    text=proc.stdout+proc.stderr;(a.output/'CPU_tests_current.log').write_text(text,encoding='utf-8')
    checks.append({'check':'unit_tests','returncode':proc.returncode,'expected_count':50,'observed_50':'Ran 50 tests' in text})
    packages={}
    for name in ['numpy','matplotlib']:
        try:packages[name]=version(name)
        except PackageNotFoundError:packages[name]=None
    report={'utc':datetime.now(timezone.utc).isoformat(),'scope':'CPU validation only, no official GPU execution or local GPU dependency installation',
            'python':sys.version,'packages':packages,'checks':checks,'python_file_sha256':identity,
            'status':'PASS_CPU_CHECKS' if proc.returncode==0 and 'Ran 50 tests' in text and all(r['returncode']==0 for r in checks) else 'FAILED'}
    (a.output/'validation.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
    print(json.dumps({k:v for k,v in report.items() if k!='python_file_sha256'},indent=2))
    return report['status']!='PASS_CPU_CHECKS'


if __name__=='__main__':raise SystemExit(main())
