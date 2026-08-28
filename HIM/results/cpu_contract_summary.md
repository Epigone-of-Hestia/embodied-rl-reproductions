# HIM CPU Contract Summary

- Command: `python -m unittest discover -s tests -v`
- Result: 6/6 passed
- Local OS: Windows 11 10.0.26200
- Python: 3.12.4
- PyTorch: 2.3.1+cpu
- CUDA: unavailable
- Scope: shape/history/successor-target/HIO-loss contract only
- Warning: PyTorch emits a NumPy 1.x/2.x binary compatibility warning with local NumPy 2.4.4; this does not establish GPU or Isaac Gym compatibility.
- Not verified: official HIMLoco import, Isaac Gym, Aliengo training, PPO/HIO runtime update, Go2 migration, sim-to-real.
