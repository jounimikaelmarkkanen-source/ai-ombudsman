# Deployment Guide

This guide covers deploying AI-Ombudsman in production. For local development, see the [README](../README.md).

---

## Prerequisites

- A Linux server (Ubuntu 22.04 LTS or Debian 12 recommended)
- At minimum: 1 vCPU, 1 GB RAM, 10 GB disk (add ~6 GB if using Ollama with qwen3:8b)
- A domain name with DNS pointing to the server
- Root or sudo access

---

## Option A: Docker Compose (Recommended)

### 1. Install Docker

```bash
curl -fsSL https://get.docker.com | sh
sudo usermod -aG docker $USER
# Log out and back in, then verify:
docker run hello-world
```

### 2. Get the code

```bash
git clone https://github.com/your-org/ai-ombudsman.git
cd ai-ombudsman
```

### 3. Configure environment

```bash
cp .env.example .env
nano .env
```

At minimum, change `ADMIN_API_KEY` to a strong random value:

```bash
openssl rand -hex 32
```

### 4. Start services

```bash
docker compose up -d
```

### 5. Verify

```bash
docker compose ps
curl http://localhost:8000/health
curl http://localhost:3000
```

### 6. Set up Nginx and TLS (see below)

---

## Option B: Manual Deployment

### System dependencies

```bash
sudo apt update
sudo apt install -y python3.12 python3.12-venv python3-pip nodejs npm nginx certbot python3-certbot-nginx
```

### Backend setup

```bash
cd /opt
sudo git clone https://github.com/your-org/ai-ombudsman.git
sudo chown -R www-data:www-data ai-ombudsman

cd ai-ombudsman/backend
python3.12 -m venv .venv
source .venv/bin/activate
pip install .
```

Configure environment:

```bash
sudo cp /opt/ai-ombudsman/.env.example /opt/ai-ombudsman/.env
sudo nano /opt/ai-ombudsman/.env
```

Create a systemd service:

```bash
sudo nano /etc/systemd/system/ai-ombudsman.service
```

```ini
[Unit]
Description=AI-Ombudsman Backend
After=network.target

[Service]
Type=exec
User=www-data
WorkingDirectory=/opt/ai-ombudsman/backend
EnvironmentFile=/opt/ai-ombudsman/.env
ExecStart=/opt/ai-ombudsman/backend/.venv/bin/uvicorn app.main:app --host 127.0.0.1 --port 8000
Restart=always
RestartSec=5

[Install]
WantedBy=multi-user.target
```

```bash
sudo systemctl daemon-reload
sudo systemctl enable --now ai-ombudsman
sudo systemctl status ai-ombudsman
```

### Frontend setup

Build the frontend:

```bash
cd /opt/ai-ombudsman/frontend
npm ci
npm run build
# Built files are in dist/
```

---

## Nginx Configuration

### Basic configuration

```bash
sudo nano /etc/nginx/sites-available/ai-ombudsman
```

```nginx
server {
    listen 80;
    server_name ai.your-municipality.fi;

    root /opt/ai-ombudsman/frontend/dist;
    index index.html;

    # API proxy
    location /api/ {
        proxy_pass http://127.0.0.1:8000/api/;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }

    location /health {
        proxy_pass http://127.0.0.1:8000/health;
    }

    # SPA fallback
    location / {
        try_files $uri $uri/ /index.html;
    }
}
```

```bash
sudo ln -s /etc/nginx/sites-available/ai-ombudsman /etc/nginx/sites-enabled/
sudo nginx -t
sudo systemctl reload nginx
```

### TLS with Let's Encrypt

```bash
sudo certbot --nginx -d ai.your-municipality.fi
```

Certbot will update the Nginx config automatically. Verify auto-renewal:

```bash
sudo certbot renew --dry-run
```

### Hardened production Nginx config

After TLS is set up, update the server block:

```nginx
server {
    listen 443 ssl http2;
    server_name ai.your-municipality.fi;

    ssl_certificate /etc/letsencrypt/live/ai.your-municipality.fi/fullchain.pem;
    ssl_certificate_key /etc/letsencrypt/live/ai.your-municipality.fi/privkey.pem;
    ssl_protocols TLSv1.2 TLSv1.3;
    ssl_ciphers ECDHE-ECDSA-AES128-GCM-SHA256:ECDHE-RSA-AES128-GCM-SHA256:ECDHE-ECDSA-AES256-GCM-SHA384:ECDHE-RSA-AES256-GCM-SHA384;
    ssl_prefer_server_ciphers off;
    ssl_session_cache shared:SSL:10m;

    add_header Strict-Transport-Security "max-age=63072000; includeSubDomains; preload" always;
    add_header X-Frame-Options "SAMEORIGIN" always;
    add_header X-Content-Type-Options "nosniff" always;
    add_header Referrer-Policy "strict-origin-when-cross-origin" always;
    add_header Content-Security-Policy "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; connect-src 'self';" always;

    gzip on;
    gzip_types text/plain text/css application/json application/javascript text/xml image/svg+xml;

    root /opt/ai-ombudsman/frontend/dist;
    index index.html;

    # Rate limiting
    limit_req_zone $binary_remote_addr zone=complaints:10m rate=5r/h;
    limit_req_zone $binary_remote_addr zone=chat:10m rate=20r/h;

    location /api/complaints {
        limit_req zone=complaints burst=2 nodelay;
        proxy_pass http://127.0.0.1:8000/api/complaints;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
    }

    location /api/chat {
        limit_req zone=chat burst=5 nodelay;
        proxy_pass http://127.0.0.1:8000/api/chat;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
    }

    location /api/ {
        proxy_pass http://127.0.0.1:8000/api/;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }

    location /health {
        proxy_pass http://127.0.0.1:8000/health;
        access_log off;
    }

    location ~* \.(js|css|png|jpg|svg|ico|woff2?)$ {
        expires 1y;
        add_header Cache-Control "public, immutable";
    }

    location / {
        try_files $uri $uri/ /index.html;
    }
}

# Redirect HTTP to HTTPS
server {
    listen 80;
    server_name ai.your-municipality.fi;
    return 301 https://$host$request_uri;
}
```

---

## PostgreSQL Setup

For production deployments with more than one municipality or significant complaint volume, use PostgreSQL instead of SQLite.

### Install PostgreSQL

```bash
sudo apt install -y postgresql postgresql-contrib
```

### Create database and user

```bash
sudo -u postgres psql <<EOF
CREATE USER ombudsman WITH PASSWORD 'choose-a-strong-password';
CREATE DATABASE ombudsman OWNER ombudsman;
GRANT ALL PRIVILEGES ON DATABASE ombudsman TO ombudsman;
EOF
```

### Update .env

```
DATABASE_URL=postgresql+asyncpg://ombudsman:choose-a-strong-password@localhost/ombudsman
```

### Run migrations

```bash
cd /opt/ai-ombudsman/backend
source .venv/bin/activate
alembic upgrade head
```

---

## Environment Variables Reference

| Variable | Default | Description |
|----------|---------|-------------|
| `DATABASE_URL` | `sqlite+aiosqlite:///./ombudsman.db` | Database connection string |
| `LLM_PROVIDER` | `template` | `template`, `ollama`, or `openai` |
| `LLM_BASE_URL` | `http://127.0.0.1:11434` | Ollama base URL |
| `LLM_MODEL` | `qwen3:8b` | Model name for Ollama / OpenAI |
| `LLM_API_KEY` | — | API key for OpenAI-compatible provider |
| `DEFAULT_LANGUAGE` | `fi` | Default response language |
| `SUPPORTED_LANGUAGES` | `fi,en,sv` | Comma-separated language codes |
| `ADMIN_API_KEY` | — | **Required in production**. Use `openssl rand -hex 32` |
| `CORS_ORIGINS` | `http://localhost:5173` | Comma-separated allowed origins |
| `HOST` | `127.0.0.1` | Backend bind address |
| `PORT` | `8000` | Backend port |
| `LOG_LEVEL` | `info` | `debug`, `info`, `warning`, `error` |

---

## Backup and Restore

### SQLite backup

```bash
# Backup (safe to run while service is running)
sqlite3 /opt/ai-ombudsman/backend/ombudsman.db ".backup /backup/ombudsman-$(date +%Y%m%d).db"

# Cron job (daily at 02:00)
0 2 * * * sqlite3 /opt/ai-ombudsman/backend/ombudsman.db ".backup /backup/ombudsman-$(date +\%Y\%m\%d).db"
```

### PostgreSQL backup

```bash
# Backup
pg_dump -U ombudsman ombudsman | gzip > /backup/ombudsman-$(date +%Y%m%d).sql.gz

# Restore
gunzip -c /backup/ombudsman-20260101.sql.gz | psql -U ombudsman ombudsman
```

---

## Monitoring Recommendations

The `/health` endpoint returns `{"status": "ok"}` when the service is running and the database is reachable. Use this for uptime monitoring.

Recommended monitoring stack:

- **Uptime**: Uptime Kuma or Grafana Cloud (free tier) polling `/health` every 60s
- **Logs**: `journalctl -u ai-ombudsman -f` or forward to Loki
- **Metrics**: The backend exposes Prometheus metrics at `/metrics` when `METRICS_ENABLED=true`
- **Alerts**: Alert on 5xx response rate > 1% or health check failures

For municipalities using Traficom's national monitoring infrastructure, configure the `/health` endpoint as the probe target.

---

## Updates

```bash
cd /opt/ai-ombudsman
git pull

# Backend
cd backend
source .venv/bin/activate
pip install .
alembic upgrade head
sudo systemctl restart ai-ombudsman

# Frontend
cd ../frontend
npm ci
npm run build
# No restart needed — nginx serves static files directly
```

With Docker:

```bash
docker compose pull
docker compose up -d
```
