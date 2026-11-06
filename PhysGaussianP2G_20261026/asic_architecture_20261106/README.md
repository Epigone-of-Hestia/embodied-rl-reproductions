# MPM ASIC architecture comparison - 2026-11-06

This is a local model stage, not an ASIC implementation or a GPU benchmark.
User instruction selects local execution; no cloud instance is created or started.

## Inputs and identity

Two actual ficus geometry snapshots, 171553 particles each, from the already verified
private Release `physgaussian-p2g-numerical-repair-20261027`. Exact tar members,
SHA256 and capture limitations are in `results/REAL_PROVENANCE.json`.
The 31st frame is from the DIRECT candidate, which did not pass full physical quality.
The selection mask is absent: full saved geometry is replayed as a potential access
workload, not as the exact selected GPU event stream. 50^3 grid and grid_lim=2 are
bound to the historical scene protocol and official default decoder.

`inputs/*_bases.bin` are derived integer stencil bases, not raw particle NPZ files.
The prototype transiently saved a 2058636-byte position subset; it was compared with
the derived base coordinates and removed. Raw archive parts and full NPZ files were
never saved locally. `FUNCTIONAL.json` preserves this fact across reruns.

## Run

Use Python 3.11+ with NumPy, pypdf and reportlab (the bundled runtime was used).
Use g++ 8.1+ with C++17. Run from this directory:

```powershell
g++ -O2 -std=c++17 model.cpp -o model.exe
.\model.exe | Set-Content results/TRAFFIC.csv -Encoding utf8
.\model.exe --verify
python analyze.py
python verify_functional.py
python verify_model.py
```

To restore the derived inputs, `python extract_real.py` uses authenticated `gh` and
stream-decompresses only the selected verified archive members through RAM.
It does not rent a server, modify GitHub, or log credentials.

## SRAM model

The exact HewlettPackard/cacti source and commit are included under `vendor/cacti`.
Its unmodified .cc files were compiled with:

```powershell
g++ -O2 -DNTHREADS=1 -pthread *.cc -o cacti.exe
python run_cacti.py
```

Run cacti with that vendor directory as cwd so relative tech_params files resolve.
18 models: 16/32/64/128/256/512KiB, 1bank/1RW, 4bank/1RW, 4bank/2RW,
45nm, RAM mode, 16B access, no ECC. Only finite SRAM fields are used; irrelevant
default offchip IO inf fields are excluded. This is not a foundry SRAM macro or
total ASIC area/power/timing. Compiler legacy warnings were retained as limitations.

## Interpretation

Cache simulation preserves original particle and 27-neighbour order; no reductions.
The bandwidth model charges at least 64B per external read/write transaction.
Fixed 4-way power-of-two set counts can leave unused SRAM. Not a global cache optimum.
D epoch mode and S require an epoch-aware downstream consumer to return logical zero
for untouched nodes. A raw dense export must pay for clearing/materialization.

The port scheduler is event-based and separately verified in Python on 1024 particles.
The larger service-model table uses conditional overlap and DDR credit assumptions.
It is not an end-to-end cycle-accurate ASIC/DDR simulation, and neither service model
is a formal physical timing bound. Front work counts are resource bounds, not a
scheduled and synthesized contribution generator.

The selected XOR shift is chosen using initial geometry only, then fixed for frame31.
Address hashing, packed tags, sector caches, fusion and epoch clearing are mature
ideas. No global mechanism novelty or full five-step hardware acceptance is claimed.

## Artifacts and cleanup

Final display PDF and rendered pages are retained in the existing project meeting
directory. All sources, inputs, results, tool versions and literature notes are
packaged and GitHub-byte-readback-verified before scoped local temporary cleanup.
Existing papers, old experiments, other chats and application runtime are untouched.
