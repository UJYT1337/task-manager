#!/usr/bin/env bash
# Деплой с Git Bash / Linux / macOS.
# НЕ перезаписывает: tasks.db, .env, email_config.py, uploads на сервере.

set -euo pipefail

ROOT="$(cd "$(dirname "$0")" && pwd)"
SERVER="${DEPLOY_SERVER:-}"
USER="${DEPLOY_USER:-root}"
REMOTE_PATH="${DEPLOY_PATH:-/opt/task-manager}"

if [[ -f "$ROOT/deploy.config.sh" ]]; then
  # shellcheck source=/dev/null
  source "$ROOT/deploy.config.sh"
fi

if [[ -z "$SERVER" ]]; then
  echo "Set DEPLOY_SERVER or create deploy.config.sh from deploy.config.example.sh"
  exit 1
fi

REMOTE="${USER}@${SERVER}"

echo "==> Deploy to ${REMOTE}:${REMOTE_PATH}"
echo "    (tasks.db, .env, email_config.py, uploads on server are kept)"

command -v rsync >/dev/null || { echo "Install rsync"; exit 1; }

rsync -avz --no-perms --omit-dir-times \
  --exclude=tasks.db \
  --exclude=venv/ \
  --exclude=.env \
  --exclude=email_config.py \
  --exclude=__pycache__/ \
  --exclude='*.pyc' \
  --exclude=.git/ \
  --exclude=.cursor/ \
  --exclude=deploy.config.ps1 \
  --exclude=static/uploads/chat/* \
  --exclude=static/uploads/avatars/* \
  --exclude=static/uploads/backgrounds/* \
  "$ROOT/" "${REMOTE}:${REMOTE_PATH}/"

ssh -o ServerAliveInterval=30 -o ServerAliveCountMax=10 "$REMOTE" "DEPLOY_PATH='$REMOTE_PATH' SERVER='$SERVER' bash '$REMOTE_PATH/deploy-remote.sh'"

echo "Done!"
