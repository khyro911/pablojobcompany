#!/usr/bin/env bash
cd "$(dirname "$0")"
[ -x .venv/bin/python ] || python3 -m venv .venv
[ -f .venv/installed_v2.ok ] || { .venv/bin/python -m pip install -r requirements.txt && touch .venv/installed_v2.ok; }
exec .venv/bin/python -m clip_office.server
