from pathlib import Path
import subprocess, json, time, hashlib
ROOT=Path(__file__).resolve().parents[1]
IV='D:/iverilog/bin/iverilog.exe';VVP='D:/iverilog/bin/vvp.exe'
def run(name,top,params=()):
    files=list((ROOT/'rtl').glob('*.v'))+list((ROOT/'vendor').glob('*.v'))+[ROOT/'sim'/f'{top}.v']
    image=ROOT/'sim'/f'{name}.vvp'
    subprocess.run([IV,'-g2012','-I',str(ROOT/'sim'),'-s',top,*params,'-o',str(image),*map(str,files)],check=True,cwd=ROOT)
    t=time.time();r=subprocess.run([VVP,str(image)],cwd=ROOT/'sim',capture_output=True,text=True,timeout=180)
    (ROOT/'results'/f'{name}.txt').write_text(r.stdout+r.stderr)
    if r.returncode or 'PASS ' not in r.stdout:raise RuntimeError(name+' failed:\n'+r.stdout+r.stderr)
    print(name,r.stdout.strip(),flush=True)
    return dict(name=name,passed=True,elapsed_seconds=time.time()-t,output=r.stdout)
if __name__=='__main__':
    import sys
    names=sys.argv[1:] or ['arithmetic','p2g_1_0','p2g_1_1','p2g_4_0','p2g_4_1','stream_1','stream_4','abort']
    records=[]
    for name in names:
        if name=='arithmetic':records.append(run(name,'tb_arithmetic'))
        elif name=='abort':records.append(run(name,'tb_abort'))
        elif name.startswith('p2g_'):
            _,lane,stall=name.split('_');records.append(run(name,'tb_p2g',[f'-Ptb_p2g.ACC_LANES={lane}',f'-Ptb_p2g.STALL={stall}']))
        elif name.startswith('stream_'):records.append(run(name,'tb_stream',[f'-Ptb_stream.ACC_LANES={name[-1]}']))
    hashes={str(p.relative_to(ROOT)).replace('\\','/'):hashlib.sha256(p.read_bytes()).hexdigest() for d in ['rtl','vendor','sim'] for p in (ROOT/d).glob('*') if p.suffix in ['.v','.hex','.vh']}
    (ROOT/'results'/('SIM_'+('_'.join(names))+'_RECEIPT.json')).write_text(json.dumps(dict(status='PASSED',runs=records,source_sha256=hashes),indent=2))
