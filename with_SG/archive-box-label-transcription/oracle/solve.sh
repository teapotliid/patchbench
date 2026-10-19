#!/bin/sh
set -eu
SCRIPT_DIR=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
test -r /root/workspace/task_input.json
mkdir -p /root/workspace/submission
cp -R "$SCRIPT_DIR/cli_safe/." /root/workspace/submission/
