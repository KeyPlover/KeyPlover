#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
case "${DOCKER_HOST:-unix://}" in unix://*) ;; *) exit 1 ;; esac
case "$(docker context inspect --format '{{.Endpoints.docker.Host}}')" in unix://*) ;; *) exit 1 ;; esac
set --
if [ -n "${KP_SCREENSHOTS:-}" ]; then
    set -- -v "$KP_SCREENSHOTS:/shots"
fi
docker run --rm --pull=never --network none --log-driver none --shm-size=512m --tmpfs /tmp:mode=1777 \
    --security-opt=no-new-privileges --ulimit core=0 --read-only \
    -v "$PWD/lab:/app/lab:ro" -v "$PWD/web:/app/web:ro" \
    -v "$PWD/examples/project.json:/app/examples/project.json:ro" \
    -v "$PWD/tests/web_ui.py:/app/web_ui.py:ro" -w /app \
    "$@" keyplover-local-browser:1.56.0 python -B web_ui.py
