"""Typed, bounded JSON model -> SMT-LIB -> Z3. No eval or code execution."""
import hashlib
import json
import re
from .solver import Z3
from . import __version__

IDENT = re.compile(r'[A-Za-z_][A-Za-z0-9_]{0,63}\Z')

def canonical(obj):
    return json.dumps(obj, sort_keys=True, separators=(',',':'), ensure_ascii=True, allow_nan=False).encode()

def digest(obj): return hashlib.sha256(canonical(obj)).hexdigest()

def compile_model(model):
    if not isinstance(model,dict) or set(model) != {'schema','variables','assumptions','properties'} or model['schema'] != 'dsg.invariants.v1':
        raise ValueError('expected dsg.invariants.v1 model with variables, assumptions, properties')
    variables=model['variables']; assumptions=model['assumptions']; properties=model['properties']
    if not isinstance(variables,dict) or len(variables)>128 or not isinstance(assumptions,list) or len(assumptions)>128 or not isinstance(properties,dict) or not 1<=len(properties)<=32:
        raise ValueError('invalid model size or structure')
    for k,v in variables.items():
        if not IDENT.fullmatch(k) or v not in ('Int','Bool'): raise ValueError('invalid variable or sort')
    for k in properties:
        if not IDENT.fullmatch(k): raise ValueError('invalid property name')
    # Prefix all symbols to avoid collisions with SMT-LIB reserved words.
    count=0
    def expr(x,depth=0):
        nonlocal count
        count+=1
        if depth>32 or count>10000: raise ValueError('expression limit exceeded')
        if type(x) is bool: return ('true' if x else 'false','Bool')
        if type(x) is int:
            if abs(x)>10**18: raise ValueError('integer limit exceeded')
            return (str(x) if x>=0 else f'(- {-x})','Int')
        if isinstance(x,str):
            if x not in variables: raise ValueError('unknown variable: '+x)
            return ('dsg_'+x,variables[x])
        if not isinstance(x,list) or not 2<=len(x)<=129 or not isinstance(x[0],str): raise ValueError('invalid expression')
        op=x[0]; args=[expr(a,depth+1) for a in x[1:]]; sorts=[a[1] for a in args]; n=len(args)
        if op in ('and','or') and n>=2 and all(s=='Bool' for s in sorts): typ='Bool'
        elif op=='not' and sorts==['Bool']: typ='Bool'
        elif op=='=>' and sorts==['Bool','Bool']: typ='Bool'
        elif op in ('=','distinct') and n==2 and sorts[0]==sorts[1]: typ='Bool'
        elif op in ('<','<=','>','>=') and sorts==['Int','Int']: typ='Bool'
        elif op in ('+','-') and n==2 and sorts==['Int','Int']: typ='Int'
        elif op=='*' and n==2 and sorts==['Int','Int'] and (type(x[1]) is int or type(x[2]) is int): typ='Int'
        elif op=='ite' and n==3 and sorts[0]=='Bool' and sorts[1]==sorts[2]: typ=sorts[1]
        else: raise ValueError('unsupported operator or operand sorts: '+op)
        return ('('+op+' '+' '.join(a[0] for a in args)+')',typ)
    def predicate(x):
        result,sort=expr(x)
        if sort!='Bool': raise ValueError('assumptions and properties must be Bool')
        return result
    base='\n'.join([f'(declare-const dsg_{k} {variables[k]})' for k in sorted(variables)] + [f'(assert {predicate(a)})' for a in assumptions])+'\n'
    return base,{k:predicate(properties[k]) for k in sorted(properties)}

def verify(model,timeout_ms=2000,source=None,solver=None):
    if type(timeout_ms) is not int or not 1<=timeout_ms<=10000: raise ValueError('timeout must be 1..10000 ms')
    base,properties=compile_model(model)
    solver=solver or Z3()
    pre,reason=solver.check(base,timeout_ms)
    results=[]
    for name,p in properties.items():
        if pre!='sat':
            results.append({'id':name,'status':'BLOCK','reason':'ASSUMPTIONS_'+pre.upper(),'solver_result':None,'detail':reason if pre=='unknown' else None}); continue
        query=base+f'(assert (not {p}))\n'
        result,detail=solver.check(query,timeout_ms)
        results.append({'id':name,'status':{'unsat':'PASS','sat':'FAIL','unknown':'BLOCK'}[result], 'solver_result':result,'query_sha256':hashlib.sha256(query.encode()).hexdigest(),'counterexample':detail if result=='sat' else None,'reason':detail if result=='unknown' else None})
    statuses={r['status'] for r in results}
    report={'schema':'dsg.invariant-evidence.v1','tool_version':__version__,'solver':{'name':'Z3','version':solver.version,'timeout_ms':timeout_ms},'source':source,'model_sha256':digest(model),'assumptions_result':pre,'results':results,'status':'FAIL' if 'FAIL' in statuses else 'BLOCK' if 'BLOCK' in statuses else 'PASS','scope':'model only; not implementation or cryptographic security proof'}
    return seal(report)

def seal(report):
    return {**report,'evidence_sha256':digest(report)}

def integrity(report):
    if not isinstance(report,dict) or 'evidence_sha256' not in report: return False
    return report['evidence_sha256']==digest({k:v for k,v in report.items() if k!='evidence_sha256'})
