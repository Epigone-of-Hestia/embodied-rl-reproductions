# PhysGaussian P2G experiment archive 2026-10-26

Full-frame G2 speedup is about 1.134x, but G1/G2 fail the predeclared stress/C noninferiority gate. No candidate qualifies as both faster and quality-accepted. Numerical diagnosis added 2026-10-27 is CPU-only and does not change the gates.

Read reports/ for the measured report and follow-up numerical explanation, src/ for implementation/tests, analysis_20261027/ for CPU diagnostics, monitor/ for the single-instance tool. The monitor config is read-only; no token/runtime state is archived.

Release: https://github.com/Epigone-of-Hestia/embodied-rl-reproductions/releases/tag/physgaussian-p2g-tests-20261026

The release contains all selected raw cloud experiment files in split archives and the complete local-stage ZIP. See archive/MANIFEST.json, PARTS.json, RESTORE.py, VERIFICATION.json and local_archive/ for exact inventories and hashes. Clone alone does not fetch Release assets. Pinned upstream code/model dependencies are retained in the verified 20261015 preservation release. No conda binaries or download caches are required.

The prior GPU was shut down by user authorization. A CPU-only instance is temporarily used for archive/readback, then will be shut down after verification; check latest verification/power receipt rather than historical report status.

## Subsequent numerical diagnosis 2026-10-27

User restarted the original 3080 Ti. The first follow-up diagnosis has completed: 24 CPU tests, 300 GPU branch checks, 150 same-input runs, a contribution-sum reference and six 32-frame trajectories. Matched mass/momentum grouping reduced descriptive stress excess by about half but no formally accepted repair or new speedup has been established. See [preparation and results](numerical_repair_20261027/). The instance remains running with no current GPU task. New raw records (541 files, 832853371 bytes) remain cloud-only and are NOT included in the old release; small code/reports/statistics are archived here. Do not release the current instance before separately backing up the new raw records.
