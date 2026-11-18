#!/bin/bash
# Sweep: {stock, cupotential} x {pme (DHFR), apoa1pme} x NSIMS concurrent sims on one GPU.
#
# Usage: ./run_sweep.sh <mps|nomps> <gpu_index> <numa_node> [nsims list]
#   mps   : starts an MPS control daemon (inside the container, so it uses the same
#           CUDA 13.4 compat driver as the clients) on that GPU, private pipe dir,
#           and sets CUDA_MPS_ACTIVE_THREAD_PERCENTAGE=200/N as in ../openmm-benchmark.
#   nomps : plain time-slicing; CUDA_MPS_PIPE_DIRECTORY points at an empty dir so
#           the clients cannot attach to any MPS daemon.
# Each process writes its own json -> results/<mode>/<engine>_<test>_<N>sims_r<i>.json
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")"

MODE=$1; GPU=$2; NUMA=$3
NSIMS_LIST=${4:-"1 2 4 6 8"}
SECONDS_PER_RUN=${SECONDS_PER_RUN:-60}
CUTOFF=${CUTOFF:-1.0}   # PME direct-space cutoff, nm
PRECISION=${PRECISION:-single}   # single | mixed
TESTS=${TESTS:-"pme apoa1pme"}
ENGINES=${ENGINES:-"stock cupotential"}
OUT=${OUT_DIR:-results/$MODE}
mkdir -p "$OUT"

export CUDA_VISIBLE_DEVICES=$GPU
BASE=/tmp/mps-cup-$USER/gpu$GPU
if [ "$MODE" = mps ]; then
    export CUDA_MPS_PIPE_DIRECTORY=$BASE/pipe CUDA_MPS_LOG_DIRECTORY=$BASE/log
    mkdir -p "$CUDA_MPS_PIPE_DIRECTORY" "$CUDA_MPS_LOG_DIRECTORY"
    ./cup_exec.sh nvidia-cuda-mps-control -d
    trap 'echo quit | ./cup_exec.sh nvidia-cuda-mps-control || true' EXIT
    sleep 2
    # MPS clients index GPUs relative to the daemon's visible set: the daemon sees only
    # physical GPU $GPU, so to the clients it is device 0.
    export CUDA_VISIBLE_DEVICES=0
else
    export CUDA_MPS_PIPE_DIRECTORY=$BASE/no-mps-pipe
    mkdir -p "$CUDA_MPS_PIPE_DIRECTORY"
fi

for ENGINE in $ENGINES; do
  for TEST in $TESTS; do
    for N in $NSIMS_LIST; do
      echo "[$(date +%T)] $MODE gpu$GPU $ENGINE $TEST cutoff=$CUTOFF precision=$PRECISION N=$N"
      if [ "$MODE" = mps ]; then
          export CUDA_MPS_ACTIVE_THREAD_PERCENTAGE=$(( 200 / N > 100 ? 100 : 200 / N ))
      fi
      pids=()
      for i in $(seq 1 "$N"); do
          f=$OUT/${ENGINE}_${TEST}_${N}sims_r${i}
          numactl --cpunodebind="$NUMA" --membind="$NUMA" \
            ./cup_exec.sh python benchmark.py --platform=CUDA --test="$TEST" \
              --seconds="$SECONDS_PER_RUN" --outfile="$f.json" --pme-cutoff="$CUTOFF" --precision="$PRECISION" \
              --device=0 --ensemble=NPT --bond-constraints=hbonds --style=table --verbose \
              --engine="$ENGINE" > "$f.log" 2>&1 &
          pids+=($!)
          sleep 0.1
      done
      fail=0
      for p in "${pids[@]}"; do wait "$p" || fail=1; done
      agg=$(python3 -c "import json,sys; v=[json.load(open(f))['benchmarks'][0]['ns_per_day'] for f in sys.argv[1:]]; print(f'{sum(v):.1f} agg ({min(v):.1f}-{max(v):.1f} per sim)')" $OUT/${ENGINE}_${TEST}_${N}sims_r*.json 2>/dev/null || echo "MISSING RESULTS")
      echo "[$(date +%T)] $MODE gpu$GPU $ENGINE $TEST N=$N -> $agg fail=$fail"
    done
  done
done
echo "[$(date +%T)] SWEEP DONE $MODE"
