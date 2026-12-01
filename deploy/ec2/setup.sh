#!/usr/bin/env bash
# One-shot installer: turns a fresh Amazon Linux 2023 EC2 instance into the
# LEGACY "on-prem style" server: nginx -> gunicorn -> Flask, MariaDB on the
# same box, photos on local disk.
#
# Usage (as ec2-user):
#   curl -fsSL https://raw.githubusercontent.com/<you>/aws-migrate-modernize-lab/main/deploy/ec2/setup.sh -o setup.sh
#   sudo REPO_URL=https://github.com/<you>/aws-migrate-modernize-lab.git bash setup.sh
set -euo pipefail

REPO_URL="${REPO_URL:?Set REPO_URL to your GitHub repo clone URL}"
BRANCH="${BRANCH:-main}"
APP_DIR=/opt/petcare
DB_PASS="${DB_PASSWORD:-$(openssl rand -hex 12)}"
SECRET="$(openssl rand -hex 24)"

echo "==> Installing packages"
dnf install -y git python3 python3-pip nginx mariadb105-server

echo "==> Starting MariaDB"
systemctl enable --now mariadb

echo "==> App user and code"
id petcare &>/dev/null || useradd --system --home "$APP_DIR" --shell /sbin/nologin petcare
if [ -d "$APP_DIR/repo/.git" ]; then
  git -C "$APP_DIR/repo" fetch origin && git -C "$APP_DIR/repo" reset --hard "origin/$BRANCH"
else
  mkdir -p "$APP_DIR"
  git clone --branch "$BRANCH" "$REPO_URL" "$APP_DIR/repo"
fi
mkdir -p "$APP_DIR/uploads"

echo "==> Python virtualenv"
python3 -m venv "$APP_DIR/venv"
"$APP_DIR/venv/bin/pip" install --quiet -r "$APP_DIR/repo/app/requirements.txt"

echo "==> Database"
mysql -uroot < "$APP_DIR/repo/app/schema.sql"
if [ "$(mysql -uroot -N -e 'SELECT COUNT(*) FROM petcare.owners')" = "0" ]; then
  mysql -uroot < "$APP_DIR/repo/app/seed.sql"
fi
mysql -uroot -e "CREATE USER IF NOT EXISTS 'petcare'@'localhost' IDENTIFIED BY '${DB_PASS}';
                 ALTER USER 'petcare'@'localhost' IDENTIFIED BY '${DB_PASS}';
                 GRANT ALL ON petcare.* TO 'petcare'@'localhost'; FLUSH PRIVILEGES;"

echo "==> Config (.env)"
if [ ! -f "$APP_DIR/.env" ]; then
  cat > "$APP_DIR/.env" <<EOF
SECRET_KEY=${SECRET}
DB_HOST=localhost
DB_USER=petcare
DB_PASSWORD=${DB_PASS}
DB_NAME=petcare
UPLOAD_DIR=${APP_DIR}/uploads
EOF
else
  # keep existing secrets but make sure the DB user matches
  sed -i "s/^DB_PASSWORD=.*/DB_PASSWORD=${DB_PASS}/" "$APP_DIR/.env"
fi
chmod 600 "$APP_DIR/.env"
chown -R petcare:petcare "$APP_DIR/uploads" "$APP_DIR/.env"
chmod -R a+rX "$APP_DIR/repo" "$APP_DIR/venv"

echo "==> systemd service"
cp "$APP_DIR/repo/deploy/ec2/petcare.service" /etc/systemd/system/petcare.service
systemctl daemon-reload
systemctl enable petcare
systemctl restart petcare

echo "==> nginx"
cp "$APP_DIR/repo/deploy/ec2/nginx-petcare.conf" /etc/nginx/conf.d/petcare.conf
nginx -t
systemctl enable --now nginx
systemctl reload nginx

sleep 2
echo "==> Health check"
curl -sf http://127.0.0.1/health && echo
echo "Done. Open http://<EC2-public-IP>/ in your browser."
