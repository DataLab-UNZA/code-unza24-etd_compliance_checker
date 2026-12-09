#!/bin/bash
# Install or update the ETD Compliance Checker on the DataLab server (run as root).
#   sudo bash deploy/install.sh <release.tar.gz>
# The release tarball holds the repository (git archive) plus the built web front end in web/out
# (cd web && npm ci && npm run build). Node is not needed on the server.
set -euo pipefail
REL=${1:?usage: install.sh release.tar.gz}
OPT=/opt/etdcheck
STAMP=$(date +%Y%m%d-%H%M%S)

# 1. System packages: LibreOffice Writer (no GUI) for Word files, and fonts metric-compatible with
#    Times New Roman / Arial (Liberation) and Calibri / Cambria (Carlito / Caladea).
apt-get install -y --no-install-recommends libreoffice-writer-nogui fonts-liberation fonts-crosextra-carlito fonts-crosextra-caladea python3-venv

# 2. Service user and folders (uploads live in /var/lib/etdcheck, created by systemd, mode 0700).
id etdcheck >/dev/null 2>&1 || useradd --system --home-dir /var/lib/etdcheck --shell /usr/sbin/nologin etdcheck
mkdir -p "$OPT"
# Mail settings for "Report a wrong result" (FR-51): root-only; the password is typed in by hand, never shipped.
install -d -m 700 -o root -g root /etc/etdcheck
if [ ! -f /etc/etdcheck/mail.env ]; then
  install -m 600 -o root -g root /dev/null /etc/etdcheck/mail.env
  printf '%s\n' 'ETDCHECK_SMTP_HOST=smtp.gmail.com' 'ETDCHECK_SMTP_PORT=587' 'ETDCHECK_SMTP_USER=' 'ETDCHECK_SMTP_PASSWORD=' \
    'ETDCHECK_MAIL_TO=datalab@unza.zm,lighton.phiri@unza.ac.zm' > /etc/etdcheck/mail.env
fi

# 3. Code: unpack the release, keep the previous one for roll-back.
[ -d "$OPT/app" ] && mv "$OPT/app" "$OPT/app.bak-$STAMP"
mkdir -p "$OPT/app" && tar -xzf "$REL" -C "$OPT/app"
[ -d "$OPT/venv" ] || python3 -m venv "$OPT/venv"
"$OPT/venv/bin/pip" install -q --upgrade pip
"$OPT/venv/bin/pip" install -q "$OPT/app[api]"
[ -d "$OPT/www" ] && mv "$OPT/www" "$OPT/www.bak-$STAMP"
cp -r "$OPT/app/web/out" "$OPT/www"
chown -R root:root "$OPT"

# 4. systemd units
install -m 644 "$OPT"/app/deploy/systemd/etdcheck-* /etc/systemd/system/
systemctl daemon-reload
systemctl enable --now etdcheck-api.service etdcheck-worker.service etdcheck-cleanup.timer
systemctl restart etdcheck-api.service etdcheck-worker.service

# 5. Apache: the settings file, included in the HTTPS virtual host once.
install -m 644 "$OPT/app/deploy/apache/etdcheck.conf" /etc/apache2/conf-available/etdcheck.conf
SITE=/etc/apache2/sites-enabled/drupal-le-ssl.conf
if ! grep -q "conf-available/etdcheck.conf" "$SITE"; then
  cp "$SITE" "/root/drupal-le-ssl.conf.bak-$STAMP"
  sed -i 's|^\(\s*\)Include /etc/apache2/conf-available/pothole-labelling.conf|&\n\1Include /etc/apache2/conf-available/etdcheck.conf|' "$SITE"
fi
apache2ctl configtest && systemctl reload apache2

# 6. Smoke check
sleep 3
curl -fsS http://127.0.0.1:8003/health && echo
curl -fsSI https://datalab.unza.zm/apps/etd-compliance/ | head -1
