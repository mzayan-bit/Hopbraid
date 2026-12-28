#!/bin/sh
set -eu
umask 077
cd "$(dirname "$0")"
if [ ! -x .venv/bin/python ]; then
    echo "Install the preview first using LOCAL_PREVIEW.md."
    exit 1
fi
echo "Hopbraid Studio runs on this Mac. Press Control-C to stop."
exec .venv/bin/python -I checks/studio_server.py --open-browser
