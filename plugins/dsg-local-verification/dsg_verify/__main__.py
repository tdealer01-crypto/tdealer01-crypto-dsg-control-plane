import argparse
import json
import subprocess
import sys
from pathlib import Path
from .core import verify,integrity,seal
from .solver import SolverUnavailable

def load(path):
    with open(path,'rb') as f: data=f.read(256*1024+1)
    if len(data)>256*1024: raise ValueError('JSON exceeds 256 KiB')
    def pairs(items):
        d={}
        for k,v in items:
            if k in d: raise ValueError('duplicate JSON key: '+k)
            d[k]=v
        return d
    return json.loads(data,object_pairs_hook=pairs,parse_constant=lambda _: (_ for _ in ()).throw(ValueError('non-finite JSON number')))

def git_identity(root):
    def git(*args): return subprocess.check_output(['git','-C',str(root),*args],text=True,stderr=subprocess.DEVNULL,timeout=5).strip()
    return {'git_commit':git('rev-parse','HEAD'),'working_tree_clean':not bool(git('status','--porcelain','--untracked-files=normal'))}

def main(argv=None):
    p=argparse.ArgumentParser(description='DSG standalone model verifier')
    sub=p.add_subparsers(dest='command',required=True)
    run=sub.add_parser('check'); run.add_argument('model'); run.add_argument('--output'); run.add_argument('--git-root',type=Path); run.add_argument('--timeout-ms',type=int,default=2000)
    audit=sub.add_parser('integrity'); audit.add_argument('report')
    a=p.parse_args(argv)
    if a.command=='integrity':
        try: ok=integrity(load(a.report))
        except (OSError,ValueError,RecursionError): ok=False
        print('HASH MATCH (not an independent proof)' if ok else 'HASH MISMATCH'); return 0 if ok else 1
    try:
        source=git_identity(a.git_root) if a.git_root else None
        report=verify(load(a.model),a.timeout_ms,source)
    except (OSError,ValueError,SolverUnavailable,subprocess.SubprocessError,RecursionError) as e:
        report=seal({'schema':'dsg.invariant-evidence.v1','status':'BLOCK','reason':str(e),'scope':'verification did not complete'})
    output=json.dumps(report,indent=2,sort_keys=True)+'\n'
    if a.output:
        try: Path(a.output).write_text(output,encoding='utf-8')
        except OSError as e: print('BLOCK: '+str(e),file=sys.stderr); return 2
    print(output,end='')
    return {'PASS':0,'FAIL':1,'BLOCK':2}[report['status']]

if __name__=='__main__': sys.exit(main())
