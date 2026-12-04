#!/bin/sh
# Probe naming, labels as layout, events, wait on output, exec, and a finished terminal.
H=$(dirname "$0")/run-isolated-hc.sh
W=$(dirname "$0")/work; mkdir -p "$W"
p() { printf '\n### `hc %s`\n```\n' "$*"; "$H" "$@" 2>&1; printf '[exit %s]\n```\n' $?; }
p run --bg --no-parent --name probe-b --cwd "$W" --label workspace=teamwork --label tab=probe-b sh
p label probe-b name=renamed
p get renamed --json
p run --bg --no-parent --name probe-c --cwd "$W" --label workspace=teamwork sh
p ls --label workspace=teamwork --table
( "$H" events --terminal probe-b --json > "$W/events.jsonl" 2>&1 & echo $! > "$W/events.pid" )
sleep 1
( sleep 1; "$H" send probe-b 'sleep 1; echo DONE-MARK' >/dev/null ) &
p wait probe-b --output DONE-MARK --timeout 15 --json
p send probe-b 'exit 3'
sleep 1
p get probe-b --json
p send probe-b 'echo x'
p ls --all --json
kill "$(cat "$W/events.pid")"
printf '\n### events seen\n```\n'; cut -c1-300 "$W/events.jsonl"; printf '```\n'
p exec --help
p exec sh -c 'echo HCID=${HC_TERMINAL_ID:-none}; exit 4'
p kill probe-c
p rm probe-b
p rm probe-c
p ls --all --json
