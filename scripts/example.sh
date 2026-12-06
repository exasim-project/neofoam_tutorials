#!/bin/bash
# Run an example end to end: copy its case to results/examples/NAME/case, mesh and run it
# with NeoFOAM (OpenFOAM-v2406 sourced), render a png per write time with pvbatch, and
# encode NAME.mp4 and NAME.gif next to the case; NAME.pvsm opens the scene in ParaView.
#   pixi run example examples/NAME [--smoke] [--executor Serial|CPU|GPU] [--raytrace]
#                                  [--render-only]
# pvbatch and ffmpeg come from the render environment; PVBATCH=/path/to/pvbatch selects
# another ParaView, e.g. Kitware's binary for --raytrace (conda-forge's has no OSPRay).
set -euo pipefail
usage="usage: pixi run example examples/NAME [--smoke] [--executor E] [--raytrace] [--render-only]"
example=$(realpath "${1:?$usage}")
shift
smoke=0 executor="" raytrace=() render_only=0
while [ $# -gt 0 ]; do
    case $1 in
        --smoke) smoke=1 ;;
        --executor) executor=${2:?$usage}; shift ;;
        --raytrace) raytrace=(--raytrace) ;;
        --render-only) render_only=1 ;;
        *) echo "$usage" >&2; exit 2 ;;
    esac
    shift
done
name=$(basename "$example")
run_dir="$PIXI_PROJECT_ROOT/results/examples/$name"
case_dir="$run_dir/case"
read -r -a pvbatch <<< "${PVBATCH:-pixi run --manifest-path $PIXI_PROJECT_ROOT -e render pvbatch}"
ffmpeg=(pixi run --manifest-path "$PIXI_PROJECT_ROOT" -e render ffmpeg -y -loglevel error)

# OpenFOAM's bashrc uses unset variables and returns non-zero
set +eu
# shellcheck disable=SC1090
source "$NEOFOAM_BASHRC" >/dev/null 2>&1
set -eu

if [ $render_only -eq 0 ]; then
    rm -rf "$run_dir"
    mkdir -p "$run_dir"
    cp -r "$example/case" "$case_dir"
    if [ $smoke -eq 1 ]; then
        grep -v '^\s*#' "$example/smoke" | while read -r file entry value; do
            [ -n "$file" ] && foamDictionary "$case_dir/$file" -entry "$entry" -set "$value" >/dev/null
        done
    fi
    if [ -n "$executor" ]; then
        foamDictionary "$case_dir/system/controlDict" -entry executor -set "$executor" >/dev/null
    fi
    # Ginkgo's fp32 AMG preconditioner (p_rgh.json) trips OpenFOAM's floating-point
    # trap on the Serial and CPU executors
    export FOAM_SIGFPE=false
    echo "running $name in $case_dir (log: $case_dir/log.*)"
    "$case_dir/Allrun"
    grep -q '^End' "$case_dir/log.incompressibleVoFNeoN" || {
        tail -20 "$case_dir/log.incompressibleVoFNeoN" >&2
        exit 1
    }
fi

touch "$case_dir/case.foam"
# the ray-traced movie sits next to the raster one
movie="$name${raytrace:+-raytrace}"
rm -rf "$run_dir/frames"
echo "rendering $name with ${pvbatch[*]} ${raytrace[*]}"
"${pvbatch[@]}" "$example/render.py" "$case_dir/case.foam" "$run_dir/frames" "${raytrace[@]}" \
    > "$run_dir/log.render" 2>&1 || { tail -20 "$run_dir/log.render" >&2; exit 1; }
"${pvbatch[@]}" "$example/render.py" "$case_dir/case.foam" "$run_dir/frames" \
    --state "$run_dir/$name.pvsm" >> "$run_dir/log.render" 2>&1
"${ffmpeg[@]}" -framerate 10 -i "$run_dir/frames/p%03d.png" -c:v libx264 -crf 18 \
    -pix_fmt yuv420p "$run_dir/$movie.mp4"
"${ffmpeg[@]}" -framerate 10 -i "$run_dir/frames/p%03d.png" -vf \
    "fps=10,scale=960:-2:flags=lanczos,split[a][b];[a]palettegen=stats_mode=diff[p];[b][p]paletteuse=dither=bayer:bayer_scale=4" \
    "$run_dir/$movie.gif"
echo "done: $run_dir/$movie.mp4, $run_dir/$movie.gif, $run_dir/$name.pvsm"
