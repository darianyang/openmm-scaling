#!/bin/bash
# Run a command with the `openmm-cup` conda env inside a thin CUDA 13.4 container.
#
# Why a container: the cuPotential plugin (nv-openmm-plugin 0.3.5) ships
# libOpenMMNvidiaCUDA.so linked against GLIBC_2.38, while these RHEL 8 nodes have
# glibc 2.28. The container (Ubuntu 24.04, glibc 2.39) supplies glibc plus the
# CUDA 13.4 forward-compat driver (libcuda R615) needed because the host driver
# is R610 (CUDA 13.3). The Python/OpenMM/plugin all come from the host conda env.
#
# Usage: ./cup_exec.sh python script.py ...
#        CUP_COMPAT=0 ./cup_exec.sh ...   # don't use the compat libcuda (debug)
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SIF="${CUP_SIF:-$HERE/container/cuda-13.4.3-base.sif}"
ENV_PREFIX="${CUP_ENV:-/maps/projects/dynaplix/people/wmd122/conda/envs/openmm-cup}"

source /usr/share/Modules/init/bash
module load singularity/3.8.7 >/dev/null 2>&1

LDP="$ENV_PREFIX/lib"
if [ "${CUP_COMPAT:-1}" = "1" ]; then
    LDP="/usr/local/cuda/compat:$LDP"
fi

exec singularity exec --nv \
    -B /maps,/projects,/tmp \
    --env "LD_LIBRARY_PATH=$LDP" \
    --env "PATH=$ENV_PREFIX/bin:/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin" \
    --env "OPENMM_PLUGIN_DIR=$ENV_PREFIX/lib/plugins" \
    --env "CONDA_PREFIX=$ENV_PREFIX" \
    "$SIF" "$@"
