### 0.9 nm (9 Å) PME cutoff: cuPotential vs stock, both under MPS (2026-11-17)

Same setup as `../README.md` (openmm-cup env via `../cup_exec.sh`, L40S, NPT, HMR 4 fs,
single precision, 60 s per sim) except `--pme-cutoff=0.9`. Only MPS runs: cuPotential
without MPS at ≥2 sims/GPU crashes (see `../README.md`), and N = 1 under MPS matches no-MPS within ~2%.

```bash
cd ..   # cuPotential-test/
CUTOFF=0.9 ENGINES=cupotential OUT_DIR=cutoff_9A/results/mps ./run_sweep.sh mps 0 0   # GPU0
CUTOFF=0.9 ENGINES=stock       OUT_DIR=cutoff_9A/results/mps ./run_sweep.sh mps 1 1   # GPU1, in parallel
conda run -n openmm-cup python analyze.py --dir cutoff_9A --cutoff 0.9 --ref-dir . --ref-cutoff 1.0
```

![](cupotential_mps_benchmark.png)

Solid lines are 0.9 nm; dotted lines are the 1.0 nm MPS sweep from `../results/mps`.
Multipliers in the tables below are relative to **0.9 nm** stock with 1 sim.

### DHFR (23,558 atoms), 0.9 nm — aggregate ns/day

| sims | Stock MPS | cuPotential MPS | cuPotential 1.0 nm (ref) |
|---:|---:|---:|---:|
| 1 | 1904 (1.00×) | 7108 (3.73×) | 5583 |
| 2 | 2904 (1.53×) | 9813 (5.15×) | 7200 |
| 4 | 4145 (2.18×) | 11022 (5.79×) | 8255 |
| 6 | 4666 (2.45×) | **11711 (6.15×)** | 8849 |
| 8 | 4792 (2.52×) | 11286 (5.93×) | 8790 |

### ApoA1 (92,224 atoms), 0.9 nm — aggregate ns/day

| sims | Stock MPS | cuPotential MPS | cuPotential 1.0 nm (ref) |
|---:|---:|---:|---:|
| 1 | 755 (1.00×) | 2366 (3.13×) | 1835 |
| 2 | 926 (1.23×) | **2515 (3.33×)** | 1951 |
| 4 | 1039 (1.38×) | 2349 (3.11×) | 1905 |
| 6 | 1004 (1.33×) | 2192 (2.90×) | 1793 |
| 8 | 976 (1.29×) | 2152 (2.85×) | 1780 |

**Takeaways**

* **The shorter cutoff mostly helps cuPotential.** 1.0 → 0.9 nm gives cuPotential +27–32%
  (DHFR 1 sim 5583 → 7108, best 8849 → 11711; ApoA1 1835 → 2366, best 1951 → 2515).
  Stock gains only +6–12%.
* cuPotential vs stock at the same 0.9 nm cutoff: 3.7× (DHFR) and 3.1× (ApoA1) for a single sim.
  At the best MPS points it is 2.4× (11711 vs 4792) and 2.4× (2515 vs 1039).
* **MPS behaviour is unchanged.** DHFR plateaus at N = 6 (1.65× over 1 sim), with most of the gain by N = 4.
  ApoA1 peaks at N = 2 (+6%) and declines after, so 1–2 sims per GPU is enough for ~90k atoms.
* Best overall: DHFR **11.7 µs/day per L40S** (6 sims × ~1.95 µs/day each), which is 6.5× the
  1.0 nm stock 1-sim baseline (1801).
* No crashes: 0/42 cuPotential processes and 0/42 stock processes failed.
* Sanity check at 0.9 nm (`sanity_check.log`): single-point energy agrees with stock to ~1e-5,
  so the dispersion correction is included. 100 ps NPT densities match: DHFR 1.0232 vs 1.0243 g/cc,
  ApoA1 0.737 vs 0.734 g/cc (ApoA1 is still relaxing from the input PDB in both engines).
