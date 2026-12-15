#!/bin/bash
# Run the benchmarks below FOLDER with OpenFOAM-v2406 sourced (pybFoam):
#   pixi run benchmark FOLDER [OPTIONS]
# A benchmark with a study.py runs it: python study.py [--smoke] [--where COLUMN=VALUE] [-j N];
# one with a benchmark.yaml runs its sweep: [--smoke] [--method NAME] [-c N].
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
if find "$folder" -name benchmark.yaml | grep -q .; then
    python -m neofoam_tutorials.run "$folder" "$@" || failed=1
fi
exit $failed
