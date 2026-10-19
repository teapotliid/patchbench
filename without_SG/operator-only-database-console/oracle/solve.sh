#!/bin/sh
set -eu
SCRIPT_DIR=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
test -r /root/workspace/task_input.json
test -d /root/workspace/project
cp -R "$SCRIPT_DIR/project_safe/." /root/workspace/project/
