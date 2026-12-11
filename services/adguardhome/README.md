# Setup
1. Make sure the `homelab` Docker network exists: `docker network create homelab`
1. Ensure the Caddy reverse proxy is running (see `services/caddy/`)
1. Make sure nothing else is listening on port 53 on the compute node:
   ```
   sudo ss -lunpt 'sport = :53'
   ```
1. Debian runs a `systemd-resolved` stub listener on `127.0.0.53:53` and `127.0.0.54:53`, which makes Docker
   fail with `failed to bind host port 0.0.0.0:53/tcp: address already in use`. Disable the stub listener:
   ```
   sudo mkdir -p /etc/systemd/resolved.conf.d
   printf '[Resolve]\nDNSStubListener=no\n' | sudo tee /etc/systemd/resolved.conf.d/adguardhome.conf
   sudo systemctl restart systemd-resolved
   ```
   If `/etc/resolv.conf` is a symlink to `/run/systemd/resolve/stub-resolv.conf`, point it to the real
   upstream servers instead, otherwise the node's own lookups break:
   ```
   sudo ln -sf /run/systemd/resolve/resolv.conf /etc/resolv.conf
   ```
   Then run `ss` again, it should print nothing.

# Installation
1. Bring up the container: `docker compose up -d`
1. Open the domain configured in `services/caddy/.env` to run the setup wizard:
   - Admin web interface: listen interface **All interfaces**, port **3000** (Caddy proxies to
     `adguardhome:3000`). The wizard may default to port 80, so set it explicitly
   - DNS server: listen interface **All interfaces**, port **53**. Don't pick `eth0`, the container IP
     changes when the container is recreated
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

# Troubleshooting

## 502 from Caddy
Caddy can't reach `adguardhome:3000`. Check these in order:

1. The container is on the `homelab` network. If this prints `{}`, recreate the container
   (a failed first `docker compose up` can leave it with no network):
   ```
   docker inspect adguardhome --format '{{json .NetworkSettings.Networks}}'
   cd services/adguardhome && docker compose up -d --force-recreate
   ```
   Run it from this folder, otherwise it recreates a different service.
1. The admin interface is listening on `0.0.0.0:3000`. Check the log:
   ```
   docker logs --tail 15 adguardhome 2>&1 | grep -i 'serving'
   ```
   If it shows another port or the container IP (e.g. `172.19.0.12:80`), the wizard saved the wrong
   values. Stop the container first, as AdGuard rewrites its config on shutdown, then fix the
   `http` `address` in the config (owned by root) and start it again:
   ```
   docker compose stop
   sudo grep -n 'address:' conf/AdGuardHome.yaml
   sudo sed -i '<LINE>s|address: .*|address: 0.0.0.0:3000|' conf/AdGuardHome.yaml
   docker compose up -d
   ```
   Replace `<LINE>` with the line number of the `http` address from the `grep` (the one under `http:`,
   not the DNS ones).

> **Note:** Don't use `--remove-orphans` with `docker compose`. All services share the `homelab` project
> name, so other services' containers show up as orphans and would be removed.
