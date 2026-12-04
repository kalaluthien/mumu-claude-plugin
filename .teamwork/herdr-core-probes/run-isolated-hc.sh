#!/bin/sh
# Run the side-by-side hc with every path in the scratch folder, never herdr's.
export XDG_STATE_HOME=${HC_PROBE_HOME:?}/state XDG_CONFIG_HOME=${HC_PROBE_HOME:?}/config XDG_DATA_HOME=${HC_PROBE_HOME:?}/data XDG_RUNTIME_DIR=${HC_PROBE_HOME:?}/run
export HC_SESSION=probe HC_SOCKET=${HC_PROBE_HOME:?}/run/hc.sock
unset HERDR_SOCKET_PATH HERDR_PANE_ID HERDR_TAB_ID HERDR_WORKSPACE_ID HERDR_ENV HERDR_BIN_PATH
exec ${HC_PROBE_HOME:?}/bin/herdr-core "$@"
