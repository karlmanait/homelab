# Architecture

```mermaid
flowchart LR
    subgraph internet["Internet"]
        user["End User Device<br/>(Tailscale)"]
        lets_encrypt["Let's Encrypt"]

        subgraph aws["AWS"]
            r53["Route 53<br/>(DNS-01 TXT records)"]
        end
    end

    subgraph compute_node["Compute Node (Tailscale)"]
        subgraph homelab_net["homelab network"]
            caddy["caddy<br/>:80 :443<br/>:2019 (metrics)"]
            vaultwarden["vaultwarden<br/>:80<br/>:3012 (WebSocket)"]
            immich["immich_server<br/>:2283"]
            storyteller["storyteller<br/>:8001"]
            jellyfin["jellyfin<br/>:8096"]
            frigate["frigate<br/>:8971"]
            papra["papra<br/>:1221"]
            grafana["grafana<br/>:3000"]
            prometheus["prometheus<br/>:9090"]
            adguardhome["adguardhome<br/>:53 (DNS)<br/>:3000 (admin)"]
            mealie["mealie<br/>:9000"]
        end

        subgraph immich_internal["immich-internal network"]
            immich_ml["immich_machine_learning<br/>:3003"]
            immich_redis["immich_redis<br/>:6379"]
            immich_pg["immich_postgres<br/>:5432"]
        end
        immich --> immich_ml
        immich --> immich_redis
        immich --> immich_pg

        subgraph prom_internal["prometheus-internal network"]
            node_exporter["node_exporter<br/>:9100"]
            cadvisor["cadvisor<br/>:8080"]
            scd40_exporter["scd40_exporter<br/>:9123"]
        end
        prometheus -.->|"scrapes metrics"| node_exporter
        prometheus -.->|"scrapes metrics"| cadvisor
        prometheus -.->|"scrapes metrics"| scd40_exporter

        subgraph gpio["GPIO header (I2C)"]
            scd40["SCD40 sensor<br/>0x62"]
        end
        scd40_exporter -->|"/dev/i2c-arm"| scd40
    end

    subgraph home_lan["Home LAN"]
        ip_cam["ip-cam (Pi Zero W)<br/>MediaMTX :8322 (RTSPS)"]
        smart_tv["Smart TV"]
    end
    frigate -->|"RTSPS pull"| ip_cam
    smart_tv -->|"DNS :53"| adguardhome
    smart_tv -->|"HTTPS via LAN"| caddy

    user -->|"HTTPS via Tailscale"| caddy

    caddy -->|"vaultwarden subdomain"| vaultwarden
    caddy -->|"immich subdomain"| immich
    caddy -->|"storyteller subdomain"| storyteller
    caddy -->|"jellyfin subdomain"| jellyfin
    caddy -->|"papra subdomain"| papra
    caddy -->|"grafana subdomain"| grafana
    caddy -->|"frigate subdomain"| frigate
    caddy -->|"adguard subdomain"| adguardhome
    caddy -->|"mealie subdomain"| mealie

    prometheus -.->|"scrapes metrics"| caddy
    grafana -->|"queries :9090"| prometheus

    caddy -->|"DNS-01 challenge"| r53
    lets_encrypt -->|"validates TXT record"| r53
    caddy -->|"requests certificates"| lets_encrypt
```

## How It Works

### Routing

Caddy acts as the single entry point, listening on ports **80** and **443**. All traffic
from the internet hits Caddy first, which routes requests to the appropriate backend
service based on the subdomain.

### TLS Certificates (Route 53 DNS-01 Challenge)

Caddy automatically obtains and renews Let's Encrypt TLS certificates using the
**DNS-01 challenge** via the Route 53 plugin. Instead of requiring an open HTTP
port for validation, Caddy:

1. Creates a temporary `_acme-challenge` TXT record in the Route 53 hosted zone
2. Let's Encrypt validates the record
3. Caddy removes the TXT record and stores the certificate

This is configured via the `tls { dns route53 }` directive in the Caddyfile.
AWS credentials (`AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY`, `AWS_REGION`)
are passed to the container through the `.env` file.

### DNS & Tailscale

The Route 53 hosted zone has an `A` record for `*.mydomain.com` pointing to
the compute node's **Tailscale IP** (e.g. `100.x.x.x`). Since Tailscale IPs are
private to the Tailscale network, only devices connected to the same Tailscale
network can reach these services — the public internet cannot resolve or route to
this address.

This means even though Caddy obtains publicly trusted Let's Encrypt certificates,
the services remain private and accessible only to authorized devices on the
Tailscale network.

### Local DNS (AdGuard Home)

Devices on the home LAN that can't run Tailscale (e.g. the Smart TV) use AdGuard Home on
the compute node as their DNS server (port **53**). A DNS rewrite resolves `*.mydomain.com`
to the compute node's **LAN IP** (e.g. `192.168.1.40`) instead of the Tailscale IP, so these
devices reach Caddy directly over the LAN with the same Let's Encrypt certificates.

AdGuard Home also blocks known ad and tracker domains and keeps a query log of every DNS
request per client. See `adguardhome/README.md` for setup.

### Monitoring (Prometheus + Grafana)

Prometheus scrapes metrics from four sources:
- **node_exporter** (`prometheus-internal` network) — CPU temperature, RAM, disk,
  network I/O, load average
- **cAdvisor** (`prometheus-internal` network) — per-container CPU, memory, network,
  and block I/O
- **Caddy** (`homelab` network) — request rate, latency percentiles, status codes,
  bytes in/out, concurrent requests
- **scd40_exporter** (`prometheus-internal` network) — CO2, temperature and relative
  humidity from the SCD40 sensor on the compute node's I2C bus (`/dev/i2c-arm`, see
  `prometheus-grafana/README.md` for wiring). Set `TEMPERATURE_OFFSET` to correct for heat from the Pi

Grafana is exposed via Caddy at a subdomain and auto-provisioned with dashboards
from `prometheus-grafana/grafana/dashboards/`. The `prometheus-internal` network
is `internal: true`, isolating the scrapers from all other services.
