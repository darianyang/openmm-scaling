### 0.9 nm (9 Å) PME cutoff, mixed precision: cuPotential vs stock under MPS (2026-11-18)

Identical to `../cutoff_9A/` (openmm-cup env via `../cup_exec.sh`, L40S, NPT, HMR 4 fs, PME 0.9 nm,
Ewald tolerance 5e-4, 60 s per sim, MPS only) except **mixed** instead of single precision.

```bash
cd ..   # cuPotential-test/
CUTOFF=0.9 PRECISION=mixed ENGINES=cupotential OUT_DIR=cutoff_9A_mixed/results/mps ./run_sweep.sh mps 0 0   # GPU0
CUTOFF=0.9 PRECISION=mixed ENGINES=stock       OUT_DIR=cutoff_9A_mixed/results/mps ./run_sweep.sh mps 1 1   # GPU1, in parallel
./cup_exec.sh python analyze.py --dir cutoff_9A_mixed --cutoff 0.9 --precision mixed --ref-dir cutoff_9A --ref-cutoff 0.9
```

![](cupotential_mps_benchmark.png)

Solid lines are mixed precision. Dotted lines are the single-precision 0.9 nm sweep from `../cutoff_9A`.
Multipliers are relative to stock, mixed, 1 sim.

### DHFR (23,558 atoms), 0.9 nm — aggregate ns/day

| sims | Stock mixed | cuPotential mixed | cuPotential single (ref) | mixed vs single |
|---:|---:|---:|---:|---:|
| 1 | 1633 (1.00×) | 5668 (3.47×) | 7108 | −20% |
| 2 | 2516 (1.54×) | 7302 (4.47×) | 9813 | −26% |
| 4 | 3597 (2.20×) | 9381 (5.75×) | 11022 | −15% |
| 6 | 4114 (2.52×) | **9889 (6.06×)** | 11711 | −16% |
| 8 | 4378 (2.68×) | 9735 (5.96×) | 11286 | −14% |

### ApoA1 (92,224 atoms), 0.9 nm — aggregate ns/day

| sims | Stock mixed | cuPotential mixed | cuPotential single (ref) | mixed vs single |
|---:|---:|---:|---:|---:|
| 1 | 652 (1.00×) | 2015 (3.09×) | 2366 | −15% |
| 2 | 811 (1.24×) | **2060 (3.16×)** | 2515 | −18% |
| 4 | 937 (1.44×) | 2040 (3.13×) | 2349 | −13% |
| 6 | 957 (1.47×) | 1965 (3.02×) | 2192 | −10% |
| 8 | 949 (1.46×) | 1906 (2.92×) | 2152 | −11% |

**Takeaways**

* **Mixed precision costs cuPotential 10–26% (mostly ~15%)**, a little more than it costs stock (3–14%).
  Stock single → mixed at 1 sim: DHFR 1904 → 1633, ApoA1 755 → 652.
* **The cuPotential advantage holds in mixed:** 3.5× (DHFR) and 3.1× (ApoA1) for one sim, and
  2.3× / 2.2× at the best MPS points (9889 vs 4378, 2060 vs 957).
* **MPS behaviour is unchanged.** DHFR plateaus at N = 6 (1.74× over 1 sim), with most of the gain by N = 4.
  ApoA1 is flat from N = 1–4, so 1–2 sims per GPU is enough for ~90k atoms.
* Best overall: DHFR **9.9 µs/day per L40S** in mixed (6 sims × ~1.65 µs/day each).
* 0.9 nm mixed is about as fast as 1.0 nm single for cuPotential at 1 sim (DHFR 5668 vs 5583, ApoA1 2015 vs 1835).
* No crashes: 0/42 cuPotential processes and 0/42 stock processes failed.
