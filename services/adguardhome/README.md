# Setup
1. Make sure the `homelab` Docker network exists: `docker network create homelab`
1. Ensure the Caddy reverse proxy is running (see `services/caddy/`)
1. Make sure nothing else is listening on port 53 on the compute node:
   ```
   ss -lunpt 'sport = :53'
   ```

# Installation
1. Bring up the container: `docker compose up -d`
1. Open the domain configured in `services/caddy/.env` to run the setup wizard:
   - Admin web interface: keep port **3000** (Caddy proxies to `adguardhome:3000`)
   - DNS server: keep port **53**
   - Create the admin user
1. The defaults are kept: AdGuard DNS filter (ad blocking), query log, statistics and upstream DNS servers

# Local DNS
The Route 53 records point to the compute node's Tailscale IP, which devices without Tailscale
(e.g. the Smart TV) can't reach. To serve the same domains over the home LAN:

1. In **Filters → DNS rewrites**, add a rewrite for your domain to the compute node's LAN IP
   (`Address` in `metal/compute-node/configs/10-end0.network`), e.g. `*.homelab.local` → `192.168.1.40`
1. Point clients to AdGuard Home as their DNS server, either:
   - **Router (recommended)** — set the DHCP DNS server to `192.168.1.40` so every LAN device gets
     ad blocking and shows up in the query log
   - **Per device** — set the DNS server manually in the device's network settings (e.g. the Smart TV)

> **Note:** If the compute node is down, clients using it as their only DNS server can't resolve
> anything. Adding a secondary DNS server on the router avoids this, but clients may then bypass
> ad blocking and the query log.

# Access
1. AdGuard Home is served through Caddy at the domain configured in `services/caddy/.env`
1. DNS queries per client are under **Query Log**, totals and top blocked domains under **Dashboard**
