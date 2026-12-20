#!/bin/sh
# Install only the pinned upstream binary into an empty temporary directory.
set -eu
work=$(mktemp -d)
curl -qfsSL --retry 2 https://github.com/bitwarden/clients/releases/download/cli-v2026.10.1/bw-linux-2026.10.1.zip -o "$work/bw.zip"
echo "eb09c3715291c21cf744819b873a255c1247b1b8b45bae138621a644ec7ad8f5  $work/bw.zip" | sha256sum --check
unzip -q "$work/bw.zip" bw -d "$work"
chmod 700 "$work/bw"
echo "82e3463fac361025804f57bbdc8070ab9b4b0459888ebeb7b771981e6003e746  $work/bw" | sha256sum --check
if [ -n "${GITHUB_PATH:-}" ]; then printf '%s\n' "$work" >>"$GITHUB_PATH"; fi
printf 'Pinned CLI directory %s\n' "$work"
