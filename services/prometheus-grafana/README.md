# Setup
1. Make sure the `homelab` Docker network exists: `docker network create homelab`
1. Ensure the Caddy reverse proxy is running (see `services/caddy/`)
1. Wire the SCD40 sensor (see below). Docker refuses to create the `scd40_exporter` container if `/dev/i2c-arm` is missing

# Installation
1. Copy `.env.example` to `.env` and set the Grafana admin credentials and `GF_SERVER_ROOT_URL`
1. Bring up the containers: `docker compose up -d --build`

# Access
1. Grafana is served through Caddy at the domain configured in `services/caddy/.env`
1. Log in with `GF_SECURITY_ADMIN_USER` / `GF_SECURITY_ADMIN_PASSWORD` from `.env`
1. Dashboards in `grafana/dashboards/` are provisioned into the **Homelab** folder

# Exporters
Custom exporters live in `exporters/<name>/` and are built by `docker compose`.

- `scd40-exporter` — CO2 (ppm), temperature (°C) and relative humidity (%) from the SCD40 on `:9123`, shown on the
  **Indoor Environment** dashboard. If the sensor reads warm from the Pi's heat, compare it against a reference
  thermometer and set `TEMPERATURE_OFFSET` (°C, subtracted from the reading) under the service's `environment:`

## SCD40 wiring
The SCD40 (CO2, temperature, humidity) connects to the I2C pins on the compute node's GPIO header. Wire it with the Pi
powered off, or if hot-plugging, connect GND first and VCC last. Pin 1 has the square solder pad, odd pins are on the
inner row.

| SCD40 | Pi 4 physical pin |
|-------|-------------------|
| VCC   | 1 (3.3V)          |
| SDA   | 3 (GPIO2)         |
| SCL   | 5 (GPIO3)         |
| GND   | 9 (GND)           |

The compute node post-flash setup exposes this bus as `/dev/i2c-arm` (see `metal/compute-node/configs/60-i2c-arm.rules`).
On the Debian kernel it is `i2c-3`, not `i2c-1` like on Raspberry Pi OS. `i2c-0`/`i2c-1` are the HDMI buses and show
every address as present when scanned. Verify the sensor shows up at `62`:
```
$ sudo apt install i2c-tools
$ sudo i2cdetect -y 3
$ ls -l /dev/i2c-arm    # -> i2c-3
```

# Notes
- `prometheus/prometheus.yml` is bind-mounted as a single file, so after a `git pull` or `rsync` the running container
  keeps the old copy. Restart after editing it: `docker compose restart prometheus`
- Check that a scrape target is healthy:
  ```
  docker exec prometheus wget -qO- 'http://localhost:9090/api/v1/targets?scrapePool=<job>' | grep -o '"health":"[a-z]*"'
  ```
