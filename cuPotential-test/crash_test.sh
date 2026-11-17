#!/bin/bash
# Characterize the cuPotential illegal-memory-access crash seen when several
# processes time-slice one GPU WITHOUT MPS. Runs NSIMS concurrent DHFR sims,
# TRIALS times per variant, and counts processes that died.
# Usage: ./crash_test.sh <gpu> <numa> [nsims] [trials] [seconds]
set -uo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")"
GPU=$1; NUMA=$2; N=${3:-4}; TRIALS=${4:-3}; SECS=${5:-20}
OUT=results/crash_test; mkdir -p "$OUT"
export CUDA_VISIBLE_DEVICES=$GPU
export CUDA_MPS_PIPE_DIRECTORY=/tmp/mps-cup-$USER/gpu$GPU/no-mps-pipe   # no MPS
mkdir -p "$CUDA_MPS_PIPE_DIRECTORY"

run_variant() {  # name engine ensemble [ENV=VAL ...]
    local name=$1 engine=$2 ens=$3; shift 3
    local died=0 total=0
    for t in $(seq 1 "$TRIALS"); do
        pids=()
        for i in $(seq 1 "$N"); do
            env "$@" numactl --cpunodebind="$NUMA" --membind="$NUMA" \
              ./cup_exec.sh python benchmark.py --platform=CUDA --test=pme --seconds="$SECS" \
                --pme-cutoff=1.0 --device=0 --ensemble="$ens" --bond-constraints=hbonds \
                --style=table --engine="$engine" > "$OUT/${name}_t${t}_r${i}.log" 2>&1 &
            pids+=($!); sleep 0.1
        done
        for p in "${pids[@]}"; do total=$((total+1)); wait "$p" || died=$((died+1)); done
    done
    echo "[$(date +%T)] variant=$name N=$N trials=$TRIALS -> died $died / $total processes"
}

run_variant default_npt   cupotential NPT
run_variant nograph_npt   cupotential NPT CUPO_PLUGIN_WHOLE_STEP_GRAPH=0
run_variant default_nvt   cupotential NVT
run_variant stock_npt     stock       NPT
echo "[$(date +%T)] CRASH TEST DONE"
