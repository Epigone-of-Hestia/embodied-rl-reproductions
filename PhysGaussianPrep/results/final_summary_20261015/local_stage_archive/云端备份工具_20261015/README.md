# PhysGaussian cloud preservation

This archive preserves all project source, model assets and experimental results present on the server at backup time, including the morning pipeline campaigns and the afternoon follow-up campaigns. Full particle/quality snapshots, the fifteen frozen P2G entries and sequential outputs, and the guarded 64-cubed failure witness are included.

The payload goes directly from the server to attachments of the existing private GitHub repository. No dataset/model/archive payload is downloaded to the control workstation. Only this tooling, manifests, receipts and links may be retained on the workstation.

## Deliberate exclusions

- `runtime/wheel-cache`, `runtime/torch-wheels`, `runtime/wheel-tmp`, `runtime/model-download-env` (reproducible downloads/caches).
- `__pycache__` and `.pytest_cache`.
- The entire installed Conda prefix: exact Conda explicit URLs, environment YAML, Pip freeze/list, CUDA/compiler/GPU information are exported instead. Rebuild editable CUDA extensions for the new target GPU; copying an old `.so` is not a portability guarantee.
- Credentials, SSH keys and unrelated system/home files are not in scope.

Original server data, environment and power state are not deleted or changed by the backup.

## Recovery on a future server

1. Authenticate to the private repository on that server; download `MANIFEST.json`, `PARTS.json`, `SHA256SUMS`, `RESTORE.py`, `VERIFICATION.json` and **every** `payload.tar.gz.partNNN` from this release. Do not assume `git clone` contains attachments.
2. Run `python RESTORE.py --assets /path/to/downloaded-assets --destination /path/to/new-empty-directory` with Python 3.9 or newer. The script verifies compressed-part SHA256 values, refuses unsafe paths and overwrites, extracts members and checks every regular file against the manifest. No concatenated archive copy is required.
3. Inspect `backup_environment/`: rebuild an isolated Conda environment from exports. Editable paths in the Pip list refer to the preserved PhysGaussian source tree; adjust paths and rebuild both CUDA extensions for the new GPU/toolchain.
4. Check model/source hashes and run preflight plus a short pilot with a **new** run ID. Do not rerun historical controllers against their existing tags. Read the archived report's interpretation limits before using measurements.

The GitHub release is published only after all compressed parts have been downloaded back to a server-side streaming reader, their SHA256 values match, and every archived regular file/link matches the source manifest. The verification receipt is separately uploaded and read back. A published receipt describes preservation, not portability testing on a second GPU host.
