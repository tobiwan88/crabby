#!/bin/bash
# Board renders and layout drawings into .artifacts/renders (not tracked).
set -euo pipefail
cd "$(dirname "$0")/.."
cli=$(command -v kicad-cli || echo /Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli)
out=.artifacts/renders
sha=$(git rev-parse --short=7 HEAD)
mkdir -p "$out"

for entry in main:ecad-1s/crabby face:ecad-face/crabby-face face-d:ecad-face-d/crabby-face; do
    name=${entry%%:*}
    board=track-c-hw-fw/${entry#*:}.kicad_pcb
    render() {
        local view=$1
        shift
        "$cli" pcb render -D GIT_SHA="$sha" -w 2000 --height 1400 --quality high \
            --background opaque "$@" -o "$out/$name-$view.png" "$board"
    }
    render top --side top
    render bottom --side bottom
    render iso --rotate "-50,0,20" --perspective --floor
    render iso-bottom --rotate "130,0,200" --perspective --floor
    for side in F:top B:bottom; do
        mirror=()
        [[ $side == B:* ]] && mirror=(-m)
        "$cli" pcb export svg ${mirror[@]+"${mirror[@]}"} -D GIT_SHA="$sha" --mode-single \
            --exclude-drawing-sheet --page-size-mode 2 \
            -l "${side%%:*}.Cu,${side%%:*}.Silkscreen,${side%%:*}.Mask,Edge.Cuts" \
            -o "$out/$name-layout-${side#*:}.svg" "$board"
    done
done
