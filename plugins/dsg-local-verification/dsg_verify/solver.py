"""Minimal binding to the real Z3 C API; no remote services."""
import ctypes as C
import ctypes.util
from pathlib import Path
import importlib.util

class SolverUnavailable(RuntimeError): pass

class Z3:
    def __init__(self):
        candidates = []
        spec = importlib.util.find_spec('z3')
        if spec and spec.origin:
            root = Path(spec.origin).parent / 'lib'
            candidates.extend(str(p) for p in root.glob('*z3*') if p.is_file() and ('.so' in p.name or p.suffix in ('.dll','.dylib')))
        found = ctypes.util.find_library('z3')
        if found: candidates.append(found)
        for name in candidates:
            try:
                self.lib = C.CDLL(name)
                self._bind()
                return
            except (OSError, AttributeError): continue
        raise SolverUnavailable('Z3 shared library not found; install z3-solver or system libz3')

    def _bind(self):
        p, s, i = C.c_void_p, C.c_char_p, C.c_int
        self.handler_type = C.CFUNCTYPE(None, p, i)
        for name, restype, args in [
            ('mk_config',p,[]),('del_config',None,[p]),('set_param_value',None,[p,s,s]),
            ('mk_context',p,[p]),('del_context',None,[p]),('set_error_handler',None,[p,self.handler_type]),
            ('get_error_msg',s,[p,i]),('mk_solver',p,[p]),('solver_inc_ref',None,[p,p]),('solver_dec_ref',None,[p,p]),
            ('solver_from_string',None,[p,p,s]),('solver_check',i,[p,p]),('solver_get_model',p,[p,p]),
            ('model_to_string',s,[p,p]),('solver_get_reason_unknown',s,[p,p]),('get_full_version',s,[])]:
            fn = getattr(self.lib, 'Z3_'+name); fn.restype = restype; fn.argtypes = args; setattr(self,name,fn)
        self.version = self.get_full_version().decode()

    def check(self, script, timeout_ms):
        cfg = self.mk_config()
        try:
            self.set_param_value(cfg,b'timeout',str(timeout_ms).encode())
            ctx = self.mk_context(cfg)
        finally: self.del_config(cfg)
        errors = []
        @self.handler_type
        def on_error(context, code):
            errors.append(self.get_error_msg(context,code).decode(errors='replace'))
        self.set_error_handler(ctx,on_error)
        solver = self.mk_solver(ctx); self.solver_inc_ref(ctx,solver)
        try:
            self.solver_from_string(ctx,solver,script.encode())
            if errors: raise ValueError('Z3: '+ '; '.join(errors))
            result = self.solver_check(ctx,solver)
            if errors: raise ValueError('Z3: '+ '; '.join(errors))
            if result == 1:
                model = self.solver_get_model(ctx,solver)
                return 'sat',self.model_to_string(ctx,model).decode() if model else ''
            if result == -1: return 'unsat',None
            reason = self.solver_get_reason_unknown(ctx,solver)
            return 'unknown',reason.decode() if reason else 'unspecified'
        finally:
            self.solver_dec_ref(ctx,solver); self.del_context(ctx)
