#!/bin/sh
# Probe hc's terminal commands with plain shell programs; log each command, exit code and output.
H=$(dirname "$0")/run-isolated-hc.sh
W=$(dirname "$0")/work; mkdir -p "$W"
p() { printf '\n### `hc %s`\n```\n' "$*"; "$H" "$@" 2>&1; printf '[exit %s]\n```\n' $?; }
p --version
p run --bg --no-parent --name probe-sh --cwd "$W" --label role=worker --label task=1707 sh
p ls --json
p get probe-sh --json
p send probe-sh 'echo HCID=$HC_TERMINAL_ID TP=$TERM_PROGRAM HERDR=$HERDR_PANE_ID; env | grep -c ^HC_'
p wait probe-sh --output HCID= --timeout 10 --json
p read probe-sh --json
p read probe-sh
p keys probe-sh e c h o space 4 2 enter
p read probe-sh --lines 5
p label probe-sh role=manager
p ls --label role=manager --json
p send probe-sh --if idle 'echo idle-ok'
p send nonexistent 'x'
p get nonexistent --json
p run --bg --no-parent --name probe-sh sh
p run --bg --no-parent --name Bad_Name sh
p interrupt probe-sh --json
p kill probe-sh --json
p ls --all --json
p rm probe-sh --json
p ls --all --json
