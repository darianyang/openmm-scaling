#!/bin/bash

NSIMS=$1 # up to 1, 2, 4, 8, etc.
export CUDA_VISIBLE_DEVICES=0
export CUDA_MPS_ACTIVE_THREAD_PERCENTAGE=$(( 200 / NSIMS )) 
# test systems: pme (DHFR, 23k atoms), apoa1pme (92k), cellulose (409k)
#SYSTEM=apoa1pme
SYSTEM=pme
for i in $(seq 1 $NSIMS); do
    echo "Running $SYSTEM using $i GPUs.."
    python benchmark.py --platform=CUDA --test=$SYSTEM --seconds=60 --outfile=benchmark_${SYSTEM}_${NSIMS}sims.json  --pme-cutoff=1.0 --device=0 --ensemble=NPT --bond-constraints=hbonds --verbose --style=table &
    sleep 0.1s
done

#CUDA_VISIBLE_DEVICES=8 python benchmark.py --platform=CUDA --test=$SYSTEM --seconds=60 --outfile=benchmark_${SYSTEM}_${NSIMS}sims.json  --pme-cutoff=1.0 --device=0 --ensemble=NPT --bond-constraints=hbonds --verbose --style=table
