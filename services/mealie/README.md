# Setup
1. Make sure the `homelab` Docker network exists: `docker network create homelab`
1. Ensure the Caddy reverse proxy is running (see `services/caddy/`)

# Installation
1. Copy `.env.example` to `.env` and set your configuration:
1. Edit the values in `.env` (base URL, timezone, etc.)
1. Create the data directory owned by the container user: `mkdir data && sudo chown 1000:1000 data`
1. Bring up the container: `docker compose up -d`

# Access
1. Mealie is served through Caddy at the domain configured in `services/caddy/.env`
1. Log in with the default credentials `changeme@example.com` / `MyPassword`
1. Change the email and password immediately, then review `/admin/site-settings`
