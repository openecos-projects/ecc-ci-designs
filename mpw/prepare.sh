#!/usr/bin/env bash
set -euo pipefail

# The runner calls this in the copied project; native iFP needs an absolute path.
exec "${1:?usage: prepare.sh ECC_BINARY}" param apply --project "$PWD" --plain \
  --set "floorplan.io_placer.io_cell.definition_file_path=$PWD/inputs/io_cell_definition.json"
