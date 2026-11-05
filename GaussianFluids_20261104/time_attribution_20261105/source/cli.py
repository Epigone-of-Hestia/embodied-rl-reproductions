import argparse,json
from rpc import rpc
p=argparse.ArgumentParser();p.add_argument('op');p.add_argument('--cmd');p.add_argument('--timeout',type=int,default=120);a=p.parse_args();print(json.dumps(rpc(a.op,**(dict(cmd=a.cmd,timeout=a.timeout) if a.cmd else {})),ensure_ascii=False))
