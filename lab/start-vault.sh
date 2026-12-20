#!/bin/sh
set -eu
umask 077
openssl req -x509 -newkey rsa:2048 -nodes -days 1 -subj /CN=localhost \
    -addext subjectAltName=DNS:localhost,IP:127.0.0.1 \
    -keyout /data/key.pem -out /data/cert.pem 2>/dev/null
if [ "${KP_RESTORE:-0}" = 1 ]; then
    # Wait for the complete database before enabling the HTTP listener.
    while [ ! -f /data/db.sqlite3 ]; do sleep 0.1; done
fi
exec /start.sh
