#!/bin/sh
set -eu
exec python -B "$(dirname "$0")/main.py" "$1" "$2"
