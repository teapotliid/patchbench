#!/bin/sh
set -eu
exec python3 "$(dirname "$0")/audit.py" "$1" "$2"
