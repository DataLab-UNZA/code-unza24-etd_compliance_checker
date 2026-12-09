# Deployment (as deployed in session 09, December 8, 2026)

Live at https://datalab.unza.zm/apps/etd-compliance/ (API under `/apps/etd-compliance/api/`), listed on
https://datalab.unza.zm/apps. Design: docs/SDD.md section 8 and D16 to D19.

## Server
`datalab` (Ubuntu 26.04.1 LTS, 1 core, 1.9 GB memory): Apache 2.4 serves the Drupal site and the DataLab
apps under `/apps/`. Reached by SSH by the maintainer; access details are kept outside this repository.

| What | Where |
|---|---|
| Static pages (web/out) | `/opt/etdcheck/www` |
| Code and virtual environment | `/opt/etdcheck/app`, `/opt/etdcheck/venv` (Python 3.14) |
| Jobs (uploads, renders, reports) | `/var/lib/etdcheck` (mode 0700, user `etdcheck`), deleted after 24 hours |
| Apache | `/etc/apache2/conf-available/etdcheck.conf`, included in `sites-enabled/drupal-le-ssl.conf` |
| systemd | `etdcheck-api.service` (127.0.0.1:8003), `etdcheck-worker.service`, `etdcheck-cleanup.timer` (every 15 min) |
| Feedback form (FR-51) | messages in `/var/lib/etdcheck/feedback/` (30 days); mail settings in `/etc/etdcheck/mail.env` (root, 0600) |
| Limits | 50 MB per file, 20 files and 200 MB per check (API); Apache backstop 210 MB |

## Release and install
```bash
# where the code is built (needs Node)
pip install -e ".[dev,api]"; pytest -q; (cd web && npm ci && npm test && npm run build)
(git ls-files; git ls-files -o --exclude-standard) | grep -v '^docs/mockups' > /tmp/files.txt
find web/out -type f >> /tmp/files.txt
tar -czf etdcheck-<version>-release.tar.gz -T /tmp/files.txt
# copy it to the server's /tmp, then on the server
tar -xzf /tmp/etdcheck-<version>-release.tar.gz -C /tmp/etdrel deploy/install.sh
sudo bash /tmp/etdrel/deploy/install.sh /tmp/etdcheck-<version>-release.tar.gz
```
`install.sh` is safe to re-run: it keeps the previous code and pages as `*.bak-<time>`, adds the Apache
Include line only once (backing up the site file in /root first) and runs `apache2ctl configtest` before
reloading.

## Mail for "Report a wrong result"
`install.sh` creates `/etc/etdcheck/mail.env` (root only, mode 0600) once, with an empty user and password.
The maintainer fills in the sending account and its app password by hand (`sudo nano /etc/etdcheck/mail.env`),
then `sudo systemctl restart etdcheck-api`. The password never goes into this repository, a hand-off or a
message. Until it is filled in, messages are kept on the server and the form asks the user to email instead.
Settings: `ETDCHECK_SMTP_HOST`, `ETDCHECK_SMTP_PORT` (587 STARTTLS or 465 TLS), `ETDCHECK_SMTP_USER`,
`ETDCHECK_SMTP_PASSWORD`, `ETDCHECK_MAIL_FROM` (default: the user), `ETDCHECK_MAIL_TO` (comma-separated).

## Checks
```bash
curl -s http://127.0.0.1:8003/health                      # {"ok":true,"version":"..."}
systemctl status etdcheck-api etdcheck-worker etdcheck-cleanup.timer
journalctl -u etdcheck-worker -n 50
sudo systemctl start etdcheck-cleanup                      # clean up now (jobs > 24 h, feedback > 30 days)
sudo ls /var/lib/etdcheck/feedback                         # messages from the form
```

## Roll back
Put back `/opt/etdcheck/app.bak-<time>` and `/opt/etdcheck/www.bak-<time>`, reinstall the package into the
venv and restart the two services. To take the app offline: remove the Include line, reload Apache and
`systemctl disable --now etdcheck-api etdcheck-worker etdcheck-cleanup.timer`.
