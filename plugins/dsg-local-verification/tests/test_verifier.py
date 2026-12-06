import copy
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from dsg_verify.core import verify, integrity, compile_model
from dsg_verify.__main__ import load
from dsg_verify.solver import Z3, SolverUnavailable

ROOT=Path(__file__).resolve().parents[1]
def sample(name='anti-amplification'):
    return load(ROOT/'examples'/f'{name}.json')

class VerificationTests(unittest.TestCase):
    def test_actual_solver(self): self.assertTrue(Z3().version)
    def test_safe(self):
        r=verify(sample()); self.assertEqual(r['status'],'PASS'); self.assertEqual(r['results'][0]['solver_result'],'unsat')
    def test_missing_guard(self):
        r=verify(sample('missing-budget-check')); self.assertEqual(r['status'],'FAIL'); self.assertTrue(r['results'][0]['counterexample'])
    def test_vacuity(self): self.assertEqual(verify(sample('inconsistent-assumptions'))['status'],'BLOCK')
    def test_tamper(self):
        r=verify(sample()); self.assertTrue(integrity(r)); r['status']='FAIL'; self.assertFalse(integrity(r))
    def test_unknown_variable(self):
        m=sample(); m['properties']['x']=['=','not_defined',0]; self.assertRaises(ValueError,compile_model,m)
    def test_type_error(self):
        m=sample();m['properties']['x']=['<=',True,0];self.assertRaises(ValueError,compile_model,m)
    def test_no_injection(self):
        m=sample();m['variables']['x) (check-sat)']='Bool';self.assertRaises(ValueError,compile_model,m)
    def test_no_empty_properties(self):
        m=sample();m['properties']={};self.assertRaises(ValueError,compile_model,m)
    def test_bool(self):
        m={'schema':'dsg.invariants.v1','variables':{'a':'Bool','b':'Bool'},'assumptions':['a',['=>','a','b']],'properties':{'required':'b'}}
        self.assertEqual(verify(m)['status'],'PASS')
    def test_unconstrained_property(self):
        m={'schema':'dsg.invariants.v1','variables':{'a':'Bool'},'assumptions':[],'properties':{'required':'a'}}
        self.assertEqual(verify(m)['status'],'FAIL')
    def test_unknown_never_pass(self):
        class Unknown:
            version='test double (not real solver evidence)'
            def check(self,*a): return 'unknown','test timeout'
        self.assertEqual(verify(sample(),solver=Unknown())['status'],'BLOCK')
    def test_unknown_property_never_pass(self):
        class UnknownProperty:
            version='test double'
            calls=0
            def check(self,*a):
                self.calls+=1
                return ('sat','') if self.calls==1 else ('unknown','test timeout')
        self.assertEqual(verify(sample(),solver=UnknownProperty())['status'],'BLOCK')
    def test_invalid_timeout(self): self.assertRaises(ValueError,verify,sample(),0)
    def test_cli_exit_codes(self):
        for name,code in [('anti-amplification',0),('missing-budget-check',1),('inconsistent-assumptions',2)]:
            with self.subTest(name=name):
                p=subprocess.run([sys.executable,'-m','dsg_verify','check',str(ROOT/'examples'/f'{name}.json')],cwd=ROOT,capture_output=True,text=True); self.assertEqual(p.returncode,code,p.stderr)
    def test_duplicate_json(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'m.json'; p.write_text('{"x":1,"x":2}'); self.assertRaises(ValueError,load,p)
    def test_cli_missing_file(self):
        p=subprocess.run([sys.executable,'-m','dsg_verify','check','absent.json'],cwd=ROOT,capture_output=True,text=True);self.assertEqual(p.returncode,2);self.assertEqual(json.loads(p.stdout)['status'],'BLOCK')
    def test_repeat_safe(self): self.assertEqual(verify(sample()),verify(sample()))
    def test_non_linear_rejected(self):
        m=sample();m['properties']['x']=['=',['*','sent','received'],1];self.assertRaises(ValueError,compile_model,m)
    def test_mixed_verdict(self):
        m=sample();m['properties']['impossible']=['<','received',0];self.assertEqual(verify(m)['status'],'FAIL')
    def test_missing_solver(self):
        from unittest.mock import patch
        with patch('dsg_verify.solver.ctypes.util.find_library',return_value=None),patch('dsg_verify.solver.importlib.util.find_spec',return_value=None): self.assertRaises(SolverUnavailable,Z3)
    def test_negative_integer(self):
        m={'schema':'dsg.invariants.v1','variables':{'a':'Int'},'assumptions':[['=','a',-4]],'properties':{'negative':['<','a',0]}};self.assertEqual(verify(m)['status'],'PASS')

if __name__=='__main__': unittest.main()
