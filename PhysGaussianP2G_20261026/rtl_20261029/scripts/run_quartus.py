"""Compile frozen source through an ASCII SUBST drive; never duplicate the project."""
from pathlib import Path
import subprocess, hashlib, json, datetime, sys, os
ROOT=Path(__file__).resolve().parents[1]
Q=Path('D:/Quartus/quartus/bin64/quartus_sh.exe')
def hashes():
    paths=[p for name in ['rtl','vendor','quartus'] for p in (ROOT/name).iterdir() if p.suffix in ['.v','.hex','.qsf','.qpf','.tcl','.sdc']]
    return {str(p.relative_to(ROOT)).replace('\\','/'):hashlib.sha256(p.read_bytes()).hexdigest() for p in paths}
if __name__=='__main__':
    if not os.path.samefile('P:/rtl/p2g_top.v',ROOT/'rtl/p2g_top.v'):
        raise RuntimeError('P: does not map to THIS project; refusing to compile another directory')
    (ROOT/'quartus/program.hex').write_bytes((ROOT/'rtl/program.hex').read_bytes())
    rev=sys.argv[1];before=hashes()
    logfile=ROOT/'results'/f'quartus_{rev}_console.txt'
    with logfile.open('w') as f:
        proc=subprocess.run([str(Q),'--flow','compile',f'P:/quartus/p2g_{rev}'],cwd='P:/quartus',stdout=f,stderr=subprocess.STDOUT)
    after=hashes()
    receipt=dict(status='COMPLETE' if proc.returncode==0 and before==after else 'FAILED',returncode=proc.returncode,source_unchanged=before==after,source_sha256=before,command=[str(Q),'--flow','compile',f'P:/quartus/p2g_{rev}'],completed_at=datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=8))).isoformat())
    (ROOT/'results'/f'QUARTUS_{rev}_RECEIPT.json').write_text(json.dumps(receipt,indent=2))
    print(json.dumps({k:v for k,v in receipt.items() if k!='source_sha256'}));sys.exit(proc.returncode)
