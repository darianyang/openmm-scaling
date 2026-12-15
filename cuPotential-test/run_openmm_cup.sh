#!/bin/bash
# run_openmm_cup.sh: run a command with OpenMM 8.4 + NVIDIA cuPotential on PANUM
#
#   run_openmm_cup.sh python my_sim.py [args...]
#   CUDA_VISIBLE_DEVICES=1 run_openmm_cup.sh python my_sim.py
#
# No conda activation needed. This runs the command with the shared `openmm-cup` env
# (`import nv_openmm_plugin as nv`) inside a thin CUDA 13.4 container, because the
# plugin needs glibc 2.38 and a newer CUDA driver than the RHEL 8 hosts have.
#
# If you want to use your own conda env, set CUP_ENV to its prefix.
# To set up the env you need:  
# OpenMM 8.4.0 (conda-forge, CUDA 13 build) + 
# nv-openmm-plugin 0.3.5 from the release's conda channel (sha256 checked against the release SHA256SUMS).
# You could run the following for example:
# curl -fL https://github.com/NVIDIA/cuPotential/releases/download/v0.3.5/nv-openmm-plugin-conda-channel-0.3.5.tar.gz | tar -xz
# CONDA_OVERRIDE_CUDA=13.4 conda create -n openmm-cup --override-channels \
#     -c file://$PWD/nv-openmm-plugin-conda-channel-0.3.5 -c conda-forge \
#     python=3.12 openmm=8.4.0 cuda-version=13.4 nv-openmm-plugin=0.3.5 numpy matplotlib
#
# The container is also shared. If you can't read it, make your own copy (~190 MB)
# and set CUP_SIF to its absolute path:
# module load singularity/3.8.7
# singularity pull cuda-13.4.3-base.sif docker://nvcr.io/nvidia/cuda:13.4.3-base-ubuntu24.04
#
# MPS (needed for 2+ cuPotential sims on one GPU; without it they crash intermittently):
# start the daemon THROUGH this script, so it uses the same CUDA driver as the sims,
# and with all GPUs visible, so each sim can pick its GPU with CUDA_VISIBLE_DEVICES.
# Your CUDA_MPS_* variables are passed into the container.
#   export CUDA_MPS_PIPE_DIRECTORY=/tmp/mps-$USER/pipe CUDA_MPS_LOG_DIRECTORY=/tmp/mps-$USER/log
#   mkdir -p $CUDA_MPS_PIPE_DIRECTORY $CUDA_MPS_LOG_DIRECTORY
#   run_openmm_cup.sh nvidia-cuda-mps-control -d          # once, CUDA_VISIBLE_DEVICES unset
#   CUDA_VISIBLE_DEVICES=1 run_openmm_cup.sh python sim1.py &
#   CUDA_VISIBLE_DEVICES=1 run_openmm_cup.sh python sim2.py &
#   wait
#   echo quit | run_openmm_cup.sh nvidia-cuda-mps-control  # stop it when done
#
# Settings (environment variables):
#   CUP_ENV=/path/env    another conda env, e.g. your clone with extra packages
#   CUP_SIF=/path/x.sif  another container image, e.g. your own pull (see above)
#   CUP_BIND=/a,/b       extra dirs to mount; /maps, /projects, /tmp, $HOME and the
#                        current dir are always visible
set -euo pipefail

HERE="$(cd "$(dirname "$(readlink -f "${BASH_SOURCE[0]}")")" && pwd)"
SIF="${CUP_SIF:-/maps/projects/dynaplix/people/wmd122/openmm-scaling/cuPotential-test/container/cuda-13.4.3-base.sif}"
ENV_PREFIX="${CUP_ENV:-/maps/projects/dynaplix/people/wmd122/conda/envs/openmm-cup}"

[ $# -gt 0 ] || { sed -n '2,/^set -euo/p' "$HERE/$(basename "$0")" | sed '$d; s/^# \{0,1\}//'; exit 1; }
[ -r "$SIF" ]                   || { echo "run_openmm_cup: container not found or not readable: $SIF (see CUP_SIF in the header)" >&2; exit 1; }
[ -x "$ENV_PREFIX/bin/python" ] || { echo "run_openmm_cup: conda env not found: $ENV_PREFIX" >&2; exit 1; }

source /usr/share/Modules/init/bash
module load singularity/3.8.7 >/dev/null 2>&1

# A daemon in the default /tmp/nvidia-mps that belongs to another user makes every CUDA
# call fail (CUDA_ERROR_MPS_CONNECTION_FAILED). Unless you chose a pipe dir, avoid it.
if [ -z "${CUDA_MPS_PIPE_DIRECTORY:-}" ] && [ -e /tmp/nvidia-mps/nvidia-cuda-mps-control.pid ] \
   && [ "$(stat -c %U /tmp/nvidia-mps/nvidia-cuda-mps-control.pid)" != "$USER" ]; then
    export CUDA_MPS_PIPE_DIRECTORY="/tmp/mps-$USER/no-mps"
    mkdir -p "$CUDA_MPS_PIPE_DIRECTORY"
fi

# Drop other envs' site-packages from PYTHONPATH (they would shadow this env's openmm);
# keep the rest, e.g. your own modules.
PYPATH=$(tr ':' '\n' <<< "${PYTHONPATH:-}" | grep -v -e site-packages -e '^$' | paste -sd: || true)

exec singularity exec --nv -B "/maps,/projects,/tmp${CUP_BIND:+,$CUP_BIND}" \
    --env "PATH=$ENV_PREFIX/bin:/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin" \
    --env "LD_LIBRARY_PATH=/usr/local/cuda/compat:$ENV_PREFIX/lib" \
    --env "OPENMM_PLUGIN_DIR=$ENV_PREFIX/lib/plugins" \
    --env "CONDA_PREFIX=$ENV_PREFIX" \
    --env "PYTHONPATH=$PYPATH" \
    --env "PYTHONNOUSERSITE=1" \
    "$SIF" "$@"
