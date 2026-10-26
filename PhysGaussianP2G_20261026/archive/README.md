# PhysGaussian P2G raw experiment preservation

Join every payload.tar.gz.partNNN in PARTS.json order, verify part SHA256, then extract into a NEW directory with path checks and verify every MANIFEST entry.

This release contains the complete selected new experiment outputs, including failed trials, N15/H15, calibration, trajectories and CUPTI traces. Pinned upstream/source/model dependencies remain in the verified 20261015 release. Conda binaries, wheels and partial download caches are excluded; exact environment exports are present. No payload was saved to the control workstation.
