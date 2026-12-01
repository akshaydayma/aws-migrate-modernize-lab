#!/usr/bin/env bash
# Pull latest code from GitHub and restart (run on the EC2 box with sudo).
set -euo pipefail
APP_DIR=/opt/petcare
BRANCH="${BRANCH:-main}"
git -C "$APP_DIR/repo" fetch origin
git -C "$APP_DIR/repo" reset --hard "origin/$BRANCH"
"$APP_DIR/venv/bin/pip" install --quiet -r "$APP_DIR/repo/app/requirements.txt"
chmod -R a+rX "$APP_DIR/repo"
systemctl restart petcare
sleep 2
curl -sf http://127.0.0.1/health && echo " <- updated and healthy"
