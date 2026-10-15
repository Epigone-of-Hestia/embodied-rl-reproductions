"""Direct CUDA 11.8 CUPTI collector; no GPU imports until the cloud factory runs."""
import json
import os
from pathlib import Path


def collector_factory():
    from torch.utils.cpp_extension import load
    root = Path(__file__).resolve().parents[1]
    build = root / 'runtime/torch-extensions/cupti_trace'
    build.mkdir(parents=True, exist_ok=True)
    toolkit = Path('/usr/local/cuda-11.8/targets/x86_64-linux')
    os.environ.setdefault('MAX_JOBS', '1')
    module = load(name='physgaussian_cupti_trace', sources=[str(root / 'src/cupti_trace.cpp')],
                  build_directory=str(build), extra_include_paths=[str(toolkit / 'include')],
                  extra_cflags=['-O2'], extra_ldflags=[f'-L{toolkit / "lib"}',
                  f'-Wl,-rpath,{toolkit / "lib"}', '-lcupti'], verbose=False)

    class Annotation:
        def __init__(self, label):
            self.label, self.guard = label, None
        def __enter__(self):
            self.guard = module.Range(self.label)
            return self
        def __exit__(self, *exc):
            self.guard.close()
            self.guard = None

    class Session:
        annotation = Annotation
        def __enter__(self):
            module.start()
            return self
        def __exit__(self, *exc):
            self.trace = module.stop()
        def export_chrome_trace(self, path):
            Path(path).write_text(json.dumps(self.trace), encoding='utf-8')
    return Session
