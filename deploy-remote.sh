#!/usr/bin/env bash
# Runs on the server after files are uploaded (called by deploy.ps1 / deploy.sh).
set -euo pipefail

DEPLOY_PATH="${DEPLOY_PATH:-/opt/task-manager}"
SERVER="${SERVER:-localhost}"

cd "$DEPLOY_PATH"

echo "==> [1/4] Python venv..."
if [ ! -d venv ]; then
  python3 -m venv venv
  echo "    Created venv"
fi

source venv/bin/activate
export PIP_DISABLE_PIP_VERSION_CHECK=1

REQ_HASH="$(sha256sum requirements.txt 2>/dev/null | awk '{print $1}')"
HASH_FILE="$DEPLOY_PATH/.requirements.sha256"
SKIP_PIP=0
if [ -n "$REQ_HASH" ] && [ -f "$HASH_FILE" ] && [ "$(cat "$HASH_FILE")" = "$REQ_HASH" ]; then
  SKIP_PIP=1
fi

if [ "$SKIP_PIP" = 1 ]; then
  echo "==> [2/4] Python packages - unchanged, skipping pip"
else
  echo "==> [2/4] Python packages - installing (PyPI may be slow, 1-3 min)..."
  pip install --default-timeout=120 --progress-bar on -r requirements.txt
  if [ -n "$REQ_HASH" ]; then
    echo "$REQ_HASH" > "$HASH_FILE"
  fi
  echo "    pip done"
fi

echo "==> [3/4] Static files and permissions..."
mkdir -p static/uploads/chat static/uploads/avatars static/uploads/backgrounds
chmod 755 static static/uploads static/uploads/chat static/uploads/avatars static/uploads/backgrounds 2>/dev/null || true
find static -type d -exec chmod 755 {} \; 2>/dev/null || true
find static -type f -exec chmod 644 {} \; 2>/dev/null || true

if [ ! -f .env ]; then
  echo "SECRET_KEY=$(python3 -c 'import secrets; print(secrets.token_hex(32))')" > .env
  cat >> .env <<'EOF'
MYSQL_HOST=127.0.0.1
MYSQL_PORT=3306
MYSQL_USER=taskmanager
MYSQL_PASSWORD=change-me
MYSQL_DATABASE=taskmanager
EOF
  echo "    Created .env on server (first deploy) - set MYSQL_PASSWORD"
fi

if [ ! -f email_config.py ] && [ -f email_config.example.py ]; then
  cp email_config.example.py email_config.py
  echo "    Created email_config.py from example - edit on server if needed"
fi

if ! mysqladmin ping -h127.0.0.1 --silent 2>/dev/null; then
  echo "    WARNING: MySQL does not respond on 127.0.0.1 - check MYSQL_* in .env"
fi

echo "==> [4/4] Restarting services..."
systemctl restart task-manager
if systemctl is-active --quiet task-manager; then
  echo "    task-manager: running"
else
  echo "    task-manager FAILED"
  journalctl -u task-manager -n 15 --no-pager
  exit 1
fi

systemctl reload nginx 2>/dev/null || true
echo "Deploy OK: http://${SERVER}/"
