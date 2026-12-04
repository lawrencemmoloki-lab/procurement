# BW Procurement Production Operations Runbook

## 1. Fresh App Installation
```bash
cd ~/frappe-bench
bench get-app https://github.com<your-org>/bw_procurement.git
bench new-site procurement.gov.bw --install-app erpnext --install-app bw_procurement
bench --site procurement.gov.bw migrate
bench --site procurement.gov.bw clear-cache
```

## 2. Production Hardening (Disable Dev Mode & Tests)
Before exposing any site to external users, disable developer mode and test execution flags:
```bash
cd ~/frappe-bench
bench --site procurement.gov.bw set-config developer_mode 0
bench --site procurement.gov.bw set-config allow_tests false
bench --site procurement.gov.bw set-config server_script_enabled 0
```
In **System Settings** (Desk), verify:
* **Max File Size (MB):** `10`
* **Allowed File Extensions:** `pdf`, `doc`, `docx`, `xls`, `xlsx`, `jpg`, `png`

## 3. Production Nginx, Supervisor & TLS Setup
Configure Supervisor process management, Nginx reverse proxy, and Let's Encrypt TLS certificates:
```bash
cd ~/frappe-bench
sudo bench setup production frappe
bench setup add-domain procurement.gov.bw --site procurement.gov.bw
bench setup nginx
sudo service nginx reload
sudo bench setup lets-encrypt procurement.gov.bw
```

## 4. SMTP Outgoing Email Configuration
1. Navigate to **Email Account → New** in Desk.
2. Configure your official relay host, port (`587` STARTTLS or `465` SSL), SMTP credentials, and sender address (e.g., `noreply@procurement.gov.bw`).
3. Check **Enable Outgoing** and **Default Outgoing**, then click **Save** and send a test email.

## 5. Automated Daily Backups & Off-Server Sync
Frappe's scheduler runs automated backups every 6 hours by default. Add an explicit daily cron entry for database + private/public file backups and off-server transfer via `rsync` or `rclone`:
```bash
# Edit crontab for the frappe user: crontab -e
0 2 * * * cd /home/frappe/frappe-bench && /usr/local/bin/bench --site procurement.gov.bw backup --with-files >> /var/log/bench-backup.log 2>&1
30 2 * * * rclone sync /home/frappe/frappe-bench/sites/procurement.gov.bw/private/backups remote:bw-procurement-backups/ --min-age 1m >> /var/log/rclone-backup.log 2>&1
# Or via rsync over SSH:
# 30 2 * * * rsync -az --delete /home/frappe/frappe-bench/sites/procurement.gov.bw/private/backups/ backupuser@backup-host:/backups/bw_procurement/
```

## 6. Disaster Recovery: Clean-Site Restore Drill
Perform a clean-site restore test monthly to verify backup integrity:
```bash
cd ~/frappe-bench
LATEST_DB=\$(ls -t sites/procurement.gov.bw/private/backups/*-database.sql.gz | head -n 1)
LATEST_PRIV=\$(ls -t sites/procurement.gov.bw/private/backups/*-private-files.tar | head -n 1)
LATEST_PUB=\$(ls -t sites/procurement.gov.bw/private/backups/*-files.tar | head -n 1)

bench new-site restore_test --mariadb-root-password <root-pw> --admin-password <admin-pw> --install-app erpnext --install-app bw_procurement
bench --site restore_test restore "\$LATEST_DB" --with-private-files "\(LATEST_PRIV" --with-public-files "\)LATEST_PUB"
bench --site restore_test migrate

# Drop temporary verification site once validated:
bench drop-site restore_test --root-password <root-pw> --force
```

## 7. Procuring Organization Onboarding & Approval
1. New procuring entities register via `/register-organization` (status defaults to `Pending`).
2. System/PPRA Administrators review entity credentials in Desk under **Organization List**.
3. Set **Status** to `Approved` and save—the controller automatically provisions the entity's default `Procurement Policy` and grants `Organization Admin` access.
4. Suspended entities (`Status = Suspended`) are immediately hidden from `/tenders` and `/tender` (returning HTTP 404).
