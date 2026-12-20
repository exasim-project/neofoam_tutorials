#!/bin/bash
# Run an optimisation tutorial in neofoam_fem's own pixi environment, as this one has no dolfinx:
#   pixi run tutorial tutorials/NAME [OPTIONS]
set -euo pipefail
if [ $# -lt 1 ] || [ ! -f "$1/run.py" ]; then
    echo "usage: pixi run tutorial tutorials/NAME [--smoke]" >&2
    exit 2
fi
folder=$1
shift
# OpenFOAM's bashrc uses unset variables and returns non-zero
set +eu
# shellcheck disable=SC1090
source "$NEOFOAM_BASHRC" >/dev/null 2>&1
set -eu
export PATH="$NEOFOAM_FEM_ENV/bin:$PATH"
# a tutorial that needs more packages names a venv on top of it (tutorials/brakeDisc)
if [ -n "${TUTORIAL_ENV:-}" ]; then
    export PATH="$TUTORIAL_ENV/bin:$PATH"
fi
export PYTHONPATH="$NEOFOAM_FEM_SRC/src:$GEMSEO_NEOFOAM_SRC/src${PYTHONPATH:+:$PYTHONPATH}"
# one thread: the dolfinx solves oversubscribe the cores otherwise
export OMP_NUM_THREADS=1
exec python -u "$folder/run.py" "$@"
