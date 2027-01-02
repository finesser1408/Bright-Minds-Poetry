# Bright Minds Poetry backend operations

The private Ubuntu VM serves Django on HTTPS port **8443**. Use the VM's private address in place of VM_PRIVATE_IP. The certificate is self-signed. Verify its fingerprint through an authenticated channel before trusting it.

| Endpoint | Purpose |
| --- | --- |
| https://VM_PRIVATE_IP:8443/admin/ | Django administration |
| https://VM_PRIVATE_IP:8443/api/gallery/ | All gallery entries |
| /api/gallery/?type=poem | Gallery poems, including image poems |
| /api/gallery/?type=publication | Publications |
| /api/poems/ | Community poem records |
| /media/ | Uploaded works and thumbnails |

The initial import contained four gallery poems, four publications, sixteen linked assets and eight accounts. A gallery entry can exist without a community poem record.

## From a push to a running release

Push reviewed changes to **master**. The VM fetches the latest master revision from GitHub every two minutes after the last check ends. It needs outbound HTTPS and no inbound webhook. Other branches do not deploy. Multiple pushes between checks deploy together at the latest commit. Unchanged revisions leave the running process alone.

1. The updater extracts only the backend into a separate release directory. It creates a Python 3.14 environment with uv, installs the pinned requirements, Gunicorn and WhiteNoise, and runs Django deployment checks, a migration consistency check, the API suite on a test database and static collection.
2. If staging succeeds, the updater stops Gunicorn, snapshots SQLite, applies migrations, switches the current symlink and starts the service. Expect a brief interruption. The previous release stays available during the build.
3. The updater verifies the HTTPS gallery against the VM certificate. A failed migration or health check triggers recovery of the previous release and database snapshot. A failed preparation leaves the current release running. The timer retries on its next check.
4. The service restarts automatically on process exit. Both the backend and the update timer start at boot.

The VM runs its own tests independently of GitHub Actions. Protect master and review migrations carefully. Anyone with push access to master can run backend code with application permissions. The root-owned deployment scripts and units require a separate reviewed installation when changed. Frontend hosting is separate.

## Operations over SSH

```sh
sudo systemctl status brightminds.service brightminds-update.timer
sudo systemctl list-timers brightminds-update.timer
sudo journalctl -u brightminds-update.service -n 60 --no-pager
sudo cat /srv/brightminds/current/.revision
git ls-remote https://github.com/finesser1408/Bright-Minds-Poetry.git refs/heads/master
```

Compare the two hashes. To check immediately, run `sudo systemctl start brightminds-update.service`. To pause automatic checks, stop `brightminds-update.timer` and check whether an update is already running. Resume with `sudo systemctl start brightminds-update.timer`. To roll back a healthy but unwanted change, revert it in Git and push the revert with any necessary compatible migrations. Avoid restoring old snapshots over newer posts.

## Storage and recovery

- Application root is /srv/brightminds. The current and previous links point to release directories. The original installation remains in the application root.
- The live db.sqlite3 and media/ stay in the application root outside releases. The updater never replaces them from Git. SQLite snapshots older than 14 days are pruned after successful deployments. Snapshots do not include media or protect against VM disk loss. Back up both off-host before destructive migrations.
- /etc/brightminds/env contains private settings. The certificate and key are in /etc/brightminds/cert.pem and /etc/brightminds/key. Keep credentials, media, database files and private keys out of Git. Renew the certificate before expiry and restart brightminds.
- vm_settings.py and vm_urls.py in the application root supply the deployment settings, static and media routing. The updater configures shared data paths for each release. Set the real FRONTEND_URL, CORS_ALLOWED_ORIGINS and SMTP settings in the environment file before enabling public email workflows.

## Reinstalling the updater on the existing VM

Requires the existing brightminds service account, application root, uv, Git, system Python, TLS files, settings and base Gunicorn service. The install commands assume the current link already exists. For the very first installation on the original flat layout only, create it with `sudo -u brightminds ln -s /srv/brightminds /srv/brightminds/current`.

Run from the reviewed repository root on the VM. Set VM_PRIVATE_IP to the address on the certificate. Substitute only the address in the two templates.

```sh
set -eu
: "${VM_PRIVATE_IP:?Set the private VM address}"
cd deploy/systemd
sudo install -d /etc/systemd/system/brightminds.service.d
sed "s/VM_PRIVATE_IP/$VM_PRIVATE_IP/g" brightminds-update | sudo tee /usr/local/sbin/brightminds-update >/dev/null
sudo chmod 755 /usr/local/sbin/brightminds-update
sed "s/VM_PRIVATE_IP/$VM_PRIVATE_IP/g" release.conf | sudo tee /etc/systemd/system/brightminds.service.d/release.conf >/dev/null
sudo install -m 644 brightminds-update.service brightminds-update.timer /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now brightminds-update.timer
```
