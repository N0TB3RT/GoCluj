# VPS setup & deploy runbook

How to provision the staging server and wire up continuous deployment.
Hosting decision: see [`hosting.md`](hosting.md) (INV-02).

**Order matters:** the DNS record must exist *before* the first deploy — Caddy
needs it to issue the HTTPS certificate.

---

## 1. Provision the VM

Any small Ubuntu 24.04 VPS works. Recommended (see hosting.md):

- **Azure for Students**: B2s (2 vCPU / 4 GB) preferred; B1s (1 vCPU / 1.9 GB)
  works but add swap (step 4).
- Image: **Ubuntu Server 24.04 LTS**, authentication: **SSH public key**.
- Note the **public IP address**.

Open inbound ports in the cloud firewall / NSG: **22** (SSH), **80** and
**443** (Caddy). Nothing else — the database stays internal.

## 2. DNS

Create an **A record** for the staging hostname (e.g.
`staging.gocluj.me`) pointing at the VM's public IP. Wait for it to resolve
(`nslookup staging.gocluj.me`) before deploying.

## 3. First login & Docker

```bash
ssh <user>@<vm-ip>          # e.g. ubuntu@<ip>

# Docker Engine + compose plugin (official repo)
sudo apt-get update
sudo apt-get install -y docker.io docker-compose-v2
sudo usermod -aG docker $USER
# log out and back in so the group applies
```

Verify: `docker --version && docker compose version`

## 4. Swap (only needed on <=2 GB RAM)

The frontend `npm run build` can exceed 1 GB. On a B1s-class VM:

```bash
sudo fallocate -l 2G /swapfile
sudo chmod 600 /swapfile
sudo mkswap /swapfile
sudo swapon /swapfile
echo '/swapfile none swap sw 0 0' | sudo tee -a /etc/fstab
```

## 5. Git access from the server

The repo is private, so the server needs read access. Easiest: a **deploy key**.

1. On your machine: `ssh-keygen -t ed25519 -f gocluj_deploy -N ""` (no passphrase).
2. GitHub repo → **Settings → Deploy keys → Add deploy key**: paste the `.pub`
   contents, leave "Allow write access" **unchecked**.
3. Copy the private key to the server: `scp gocluj_deploy <user>@<vm-ip>:~/.ssh/gocluj_deploy`
   (create `~/.ssh` with `chmod 700` first).
4. On the server, add a host alias so git uses the key for github.com:

```
# ~/.ssh/config on the server
Host github.com
  IdentityFile ~/.ssh/gocluj_deploy
```

5. Clone the repo:

```bash
sudo mkdir -p /opt/gocluj && sudo chown $USER /opt/gocluj
cd /opt
GIT_SSH_COMMAND="ssh -i ~/.ssh/gocluj_deploy" git clone git@github.com:N0TB3RT/GoCluj.git gocluj
cd gocluj
```

(If `/opt` is not writable, use `~/gocluj` and update the deploy path in
`.github/workflows/deploy.yml` accordingly.)

## 6. `.env` on the server

In `/opt/gocluj/.env` (never commit it):

```dotenv
POSTGRES_USER=gocluj
POSTGRES_PASSWORD=<strong-random-password>
POSTGRES_DB=gocluj
DATABASE_URL=postgresql+psycopg2://gocluj:<strong-random-password>@db:5432/gocluj

DOMAIN=staging.gocluj.me
CORS_ORIGINS=https://staging.gocluj.me

INGEST_URL=http://backend:8000/api/ingest/events
INGEST_TOKEN=<strong-random-token>
HTTPCACHE_ENABLED=0
SCRAPER_LOG_LEVEL=INFO
```

Generate secrets with e.g. `openssl rand -hex 24`.

## 7. Firewall

```bash
sudo ufw allow OpenSSH
sudo ufw allow 80/tcp
sudo ufw allow 443/tcp
sudo ufw enable
```

## 8. GitHub secrets for CD

Repo → **Settings → Secrets and variables → Actions → New repository secret**:

| Secret | Value |
|---|---|
| `VPS_HOST` | VM public IP or hostname |
| `VPS_USER` | SSH user (e.g. `ubuntu`) |
| `VPS_SSH_KEY` | Private key whose `.pub` is in the user's `~/.ssh/authorized_keys` |
| `VPS_PORT` | Optional, only if SSH isn't on 22 |

The GitHub Actions key is separate from the repo deploy key: generate another
key pair (`ssh-keygen -t ed25519`), put the **public** key in
`~/.ssh/authorized_keys` on the server, and the **private** key in `VPS_SSH_KEY`.

## 9. First deploy & verify

Merging to `main` (or **Actions → Deploy → Run workflow**) runs:

```bash
cd /opt/gocluj
git fetch origin main && git reset --hard origin/main
docker compose -f docker-compose.yml -f docker-compose.prod.yml --env-file .env up -d --build
```

Then check:

- `https://staging.gocluj.me` loads the app over HTTPS
- `https://staging.gocluj.me/api/events` returns JSON
- `docker compose ... ps` on the server shows `db`, `backend`, `frontend` up;
  no `pgadmin`, no published DB port

Migrations run automatically on backend start (`alembic upgrade head`).

### Server-local overrides

If `/opt/gocluj/docker-compose.local.yml` exists on the server, the deploy
adds `-f docker-compose.local.yml` automatically. Use it for untracked,
server-only tweaks — e.g. mounting an alternate `Caddyfile` with different
ACME settings — without committing secrets or environment specifics. Caddy
certificates persist in the `caddy_data`/`caddy_config` volumes, so redeploys
no longer re-issue certificates (this previously hit Let's Encrypt's
5-certs/week rate limit; the fallback is a ZeroSSL Caddyfile with EAB kept
on the server only).

## 10. Branch protection (one-time, repo admin)

Repo → **Settings → Branches → Add branch ruleset** (or classic branch
protection) for `main`:

- Require a pull request before merging
- Require status checks to pass: `backend`, `scraper`, `frontend`, `docker`
  (they appear after the first CI run)
- Optionally: require branches to be up to date
