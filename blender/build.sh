#!/usr/bin/env bash
# Rebuild the Blender model from the numbers at the top of tools/make_revF.py.
set -euo pipefail
cd "$(dirname "$0")/.."
(cd tools && python3 make_revF.py)
blender -b --factory-startup -noaudio -P blender/build_fob.py -- tools/revF_model.json blender/fob-01-revF.blend
