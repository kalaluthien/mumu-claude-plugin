#!/bin/sh
# Run one hc command against the isolated core and append it, its exit code and output to the Claude probe log.
H=$(dirname "$0")/run-isolated-hc.sh; L=$(dirname "$0")/${PROBE_LOG:-probe-claude.log}
printf '\n### `hc %s`\n```\n' "$*" >> "$L"; "$H" "$@" >> "$L" 2>&1; rc=$?; printf '[exit %s]\n```\n' $rc >> "$L"
