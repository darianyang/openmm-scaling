### cuPotential × MPS benchmarking (L40S, sbinlabgdpx01fl)

Does NVIDIA's cuPotential OpenMM plugin (`nv-openmm-plugin` 0.3.5) stack with MPS?
Same settings as `../openmm-benchmark`: NPT, PME 1.0 nm cutoff, HBonds + HMR 1.5 amu,
4 fs, single precision, 60 s timing per sim, DHFR (`pme`) and ApoA1 (`apoa1pme`).

## Setup (outside Docker)

Installing the conda package directly on panum **does not work**: the plugin's
`libOpenMMNvidiaCUDA.so` needs `GLIBC_2.38` (RHEL 8 has 2.28), and the wheel is
`manylinux_2_38`. It is also built for CUDA 13.4, while the host driver is R610 (CUDA 13.3).

So:
1. **Conda env `openmm-cup`** (lives in `/maps/projects/dynaplix/people/wmd122/conda/envs/openmm-cup`):
   OpenMM 8.4.0 (conda-forge, CUDA 13 build) + `nv-openmm-plugin` 0.3.5 from the release's
   conda channel (sha256 checked against the release `SHA256SUMS`).
   ```bash
   curl -fL https://github.com/NVIDIA/cuPotential/releases/download/v0.3.5/nv-openmm-plugin-conda-channel-0.3.5.tar.gz | tar -xz
   CONDA_OVERRIDE_CUDA=13.4 conda create -n openmm-cup --override-channels \
       -c file://$PWD/nv-openmm-plugin-conda-channel-0.3.5 -c conda-forge \
       python=3.12 openmm=8.4.0 cuda-version=13.4 nv-openmm-plugin=0.3.5 numpy matplotlib
   ```
2. **Thin container** `container/cuda-13.4.3-base.sif` (gitignored; recreate with
   `singularity pull container/cuda-13.4.3-base.sif docker://nvcr.io/nvidia/cuda:13.4.3-base-ubuntu24.04`).
   It only provides glibc 2.39 and the CUDA 13.4 forward-compat driver
   (`/usr/local/cuda/compat`, libcuda R615; OK on L40S as a data-center GPU).
   Use `module load singularity/3.8.7`: `apptainer/1.4.0-rc` fails here (no user namespaces, no suid).
3. **`./cup_exec.sh <cmd>`** runs any command with the `openmm-cup` env inside that container,
   e.g. `./cup_exec.sh python benchmark.py ...`.

The stock-OpenMM arm runs in the same env/container with the plugin off. Cross-check:
the host `openmm` env (OpenMM 8.2, CUDA 11.8, no container) gives 1786 / 709 ns/day for
DHFR / ApoA1, vs 1801 / 723 here, so the container and compat layer cost nothing.

## Files

* `benchmark.py`: `../openmm-benchmark/benchmark.py` + `--engine {stock,cupotential}`.
  `cupotential` swaps in `nv.NonbondedForce`, `nv.LangevinMiddleIntegrator`, and
  `nv.MonteCarloBarostat`, and drops the `CMMotionRemover` (the nv integrator removes COM itself).
* `run_sweep.sh <mps|nomps> <gpu> <numa>`: engines × systems × N = 1, 2, 4, 6, 8 concurrent sims.
  MPS mode starts its own `nvidia-cuda-mps-control` *inside the container*, so the daemon uses
  the same compat driver as the clients, with a private pipe dir.
  It sets `CUDA_MPS_ACTIVE_THREAD_PERCENTAGE=200/N`, as before.
  Each sim writes its own json, so aggregate = true sum. The old script had every sim
  write and delete the same file, and the plot multiplied `benchmarks[0]` by N.
* `analyze.py`: writes `results/summary.{csv,md}` and `cupotential_mps_benchmark.{pdf,png}`.
* `sanity_check.py` / `sanity_check.log`: stock vs plugin energies and a 100 ps NPT run.
* `crash_test.sh`: repeats the no-MPS multi-process crash (see below).
* `cutoff_9A/`: the same sweep at a 0.9 nm cutoff, MPS only. cuPotential gets +27–32%;
  best is DHFR at 11.7 µs/day per L40S. See `cutoff_9A/README.md`.
* `cutoff_9A_mixed/`: the 0.9 nm sweep in mixed precision. See `cutoff_9A_mixed/README.md`.
* `run_openmm_cup.sh`: run your own OpenMM + cuPotential script in the container. See the script header.

Note: under MPS, clients index GPUs relative to the daemon's visible set, so `run_sweep.sh`
sets `CUDA_VISIBLE_DEVICES=0` for clients after starting a daemon on GPU `<gpu>`. This only
matters for `<gpu>` ≠ 0, and all MPS runs in `results/` were on GPU0, so they are unaffected.

## Results (2026-11-17)

![](cupotential_mps_benchmark.png)

Aggregate ns/day summed over all concurrent sims on one L40S, with the multiplier vs stock
OpenMM 1 sim no MPS in brackets. `*` = at least one process crashed; the value sums the
survivors only, so it is unreliable.

### DHFR (23,558 atoms) — aggregate ns/day (× vs stock, 1 sim, no MPS)

| sims | Stock OpenMM no MPS | Stock OpenMM MPS | cuPotential no MPS | cuPotential MPS |
|---:|---:|---:|---:|---:|
| 1 | 1801 (1.00×) | 1765 (0.98×) | 5590 (3.10×) | 5583 (3.10×) |
| 2 | 1436 (0.80×) | 2691 (1.49×) | 3482 (1.93×) * | 7200 (4.00×) |
| 4 | 1464 (0.81×) | 3736 (2.07×) | 4531 (2.52×) * | 8255 (4.58×) |
| 6 | 1462 (0.81×) | 4138 (2.30×) | 5051 (2.80×) | 8849 (4.91×) |
| 8 | 1494 (0.83×) | 4282 (2.38×) | 3630 (2.02×) * | 8790 (4.88×) |

### ApoA1 (92,224 atoms) — aggregate ns/day (× vs stock, 1 sim, no MPS)

| sims | Stock OpenMM no MPS | Stock OpenMM MPS | cuPotential no MPS | cuPotential MPS |
|---:|---:|---:|---:|---:|
| 1 | 723 (1.00×) | 712 (0.98×) | 1852 (2.56×) | 1835 (2.54×) |
| 2 | 669 (0.93×) | 875 (1.21×) | 1344 (1.86×) * | 1951 (2.70×) |
| 4 | 653 (0.90×) | 978 (1.35×) | 1364 (1.89×) * | 1905 (2.63×) |
| 6 | 657 (0.91×) | 982 (1.36×) | 1666 (2.30×) | 1793 (2.48×) |
| 8 | 659 (0.91×) | 962 (1.33×) | 1583 (2.19×) * | 1780 (2.46×) |

**Takeaways**

* **cuPotential alone:** 3.1× (DHFR) and 2.6× (ApoA1) for a single sim.
  The sanity check passes: single-point energies match stock to ~3e-5 relative,
  and 100 ps NPT density and ⟨PE⟩ track stock (`sanity_check.log`).
* **cuPotential + MPS stack for small systems.** DHFR reaches 8849 ns/day at 6 sims:
  4.9× stock 1-sim, 2.1× the best stock+MPS (4282), and 1.6× cuPotential 1-sim.
  Most of the MPS gain is in by N = 4.
* **Not for large systems.** ApoA1 + cuPotential is already ~GPU-saturated: MPS adds
  at most 6% (1951 at N = 2) and slowly loses throughput beyond that. Stock+MPS on
  ApoA1 tops out at 982, so cuPotential alone (1 sim) is still ~1.9× better.
* MPS with 1 sim costs nothing, for stock or cuPotential.

**No MPS + cuPotential + ≥2 sims on a GPU crashes.** It's intermittent: 12/39 processes
in the sweep and 6/24 in `crash_test.sh` died with an illegal memory access at
`CudaNonbondedKernels.cu:1663`, or a silent abort. Both NVT and NPT are affected.
Under MPS: 0/42 processes died, and stock never crashed.
`CUPO_PLUGIN_WHOLE_STEP_GRAPH=0` avoided it in the one test (0/12), at a throughput cost,
but this was not pursued further. **Use cuPotential either 1 sim per GPU or under MPS.**
