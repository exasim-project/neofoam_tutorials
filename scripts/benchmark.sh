#!/bin/bash
# Run the benchmarks below FOLDER with OpenFOAM-v2406 sourced (pybFoam):
#   pixi run benchmark FOLDER [OPTIONS]
# Each study.py below it runs: python study.py [--smoke] [--where COLUMN=VALUE] [-j N].
set -uo pipefail
# OpenFOAM's bashrc uses unset variables and returns non-zero
set +u
# shellcheck disable=SC1090
source "$NEOFOAM_BASHRC" >/dev/null 2>&1
set -u
folder=$1
shift
failed=0
while IFS= read -r study; do
    echo "python $study $*"
    python "$study" "$@" || failed=1
done < <(find "$folder" -name study.py -not -path "*/results/*" | sort)
exit $failed
