#!/usr/bin/env bash
set -euo pipefail

exec python3 ./prepare.py "${1:?usage: prepare.sh ECC_BINARY}"
