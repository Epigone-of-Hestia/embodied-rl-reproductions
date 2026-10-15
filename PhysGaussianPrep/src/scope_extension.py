"""A profiler marker for pinned torch 2.0; loaded only for profiled cloud runs."""
import os
from pathlib import Path


def native_annotation_factory():
    from torch.utils.cpp_extension import load
    root = Path(__file__).resolve().parents[1]
    folder = root / 'runtime/torch-extensions/budget_scope'
    folder.mkdir(parents=True, exist_ok=True)
    os.environ.setdefault('MAX_JOBS', '1')
    module = load(name='physgaussian_budget_scope', sources=[str(root / 'src/correlation_scope.cpp')],
                  build_directory=str(folder), extra_cflags=['-O2'], verbose=False)

    class Annotation:
        def __init__(self, label):
            self.label, self.guard = label, None
        def __enter__(self):
            self.guard = module.BudgetRange(self.label)
            return self
        def __exit__(self, *exc):
            self.guard.close()
            self.guard = None
    return Annotation
