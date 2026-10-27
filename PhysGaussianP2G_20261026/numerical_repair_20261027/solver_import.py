"""Resolve the official namespace directory before its same-name .py file."""
import importlib.machinery
from pathlib import Path
import sys
import types


def pin_solver_package(source):
    directory=Path(source).resolve()/'mpm_solver_warp'
    if not directory.is_dir():raise ValueError('missing solver directory')
    current=sys.modules.get('mpm_solver_warp')
    if current is not None:
        if list(getattr(current,'__path__',[]))!=[str(directory)]:
            raise RuntimeError('different solver package already imported')
        return current
    module=types.ModuleType('mpm_solver_warp');module.__path__=[str(directory)]
    module.__package__='mpm_solver_warp'
    module.__spec__=importlib.machinery.ModuleSpec('mpm_solver_warp',loader=None,is_package=True)
    module.__spec__.submodule_search_locations=[str(directory)]
    sys.modules['mpm_solver_warp']=module
    return module
