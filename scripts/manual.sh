#!/bin/bash
# Rebuild from the current assembly, then optionally print with local Chrome.
set -euo pipefail
cd "$(dirname "$0")/.."
python3 scripts/parts.py
rm -rf track-a-cad/out/manual/img
blender -b --python-exit-code 1 -P scripts/lego_crabby.py
python3 scripts/manual.py
python3 scripts/manual.py --check
.venv/bin/python scripts/manual_gate.py
if [[ "${1:-}" == "--pdf" ]]; then
    cd track-a-cad/out/manual
    profile=$(mktemp -d)
    trap 'rm -rf "$profile"' EXIT
    chrome=${CHROME:-"/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"}
    for page in index parts fit-check; do
        "$chrome" --headless --disable-gpu --user-data-dir="$profile" --no-pdf-header-footer \
            --print-to-pdf="$profile/$page.pdf" "file://$PWD/$page.html"
        test -s "$profile/$page.pdf"
        mv "$profile/$page.pdf" .
    done
fi
