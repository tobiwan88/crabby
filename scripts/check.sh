#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."
mkdir -p track-a-cad/solidcraft
bash .agents/skills/esp32-firmware/scripts/host_test.sh track-c-hw-fw/motion
bash .agents/skills/esp32-firmware/scripts/host_test.sh track-c-hw-fw/persona
python3 scripts/check_repo.py
python3 track-c-hw-fw/ecad-1s/check.py
python3 track-b-sim/power_1s.py > /dev/null
python3 -I .agents/skills/solidcraft-cad/scripts/sc_build.py
.venv/bin/python .agents/skills/solidcraft-cad/scripts/stl_check.py
.venv/bin/python track-a-cad/assembly.py
python3 scripts/parts.py
.venv/bin/python track-b-sim/budget.py
if [[ "${1:-}" == "--render" ]]; then blender -b -t 6 -P track-a-cad/render.py; fi
if [[ "${1:-}" == "--plates" ]]; then
    .venv/bin/python track-a-cad/plates.py
    .venv/bin/python track-b-sim/budget.py  # now with sliced grams
    blender -b -t 6 -P track-a-cad/render.py -- --fixed
    .venv/bin/python track-a-cad/kit.py
fi
echo 'Design checks finished. Powered build remains on hold. Run KiCad ERC/DRC separately.' 
