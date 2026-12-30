#!/usr/bin/env bash
cd "$(dirname "$0")"
# an update left a new launcher: swap it in and run that one instead
if [ -f start.sh.next ]; then mv start.sh.next start.sh; exec bash start.sh; fi
[ -d .venv ] || python3 -m venv .venv
source .venv/bin/activate
while true; do
  pip install -q -r requirements.txt
  python app.py
  code=$?
  [ "$code" = "42" ] || break   # 42 = the Update button installed a new version
  echo "Updated! Starting the new version..."
  if [ -f start.sh.next ]; then mv start.sh.next start.sh; exec bash start.sh; fi
done
