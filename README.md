<div align="center">

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/skabelkina/ha-rtitek-r5m/main/custom_components/rtitek_r5m/brand/dark_logo.png">
  <img alt="Rti-Tek R5M" src="https://raw.githubusercontent.com/skabelkina/ha-rtitek-r5m/main/custom_components/rtitek_r5m/brand/logo.png" width="220">
</picture>

# Rti-Tek R5M for Home Assistant

[![Open your Home Assistant instance and open a repository in the Marketplace.](https://my.home-assistant.io/badges/marketplace_repository.svg)](https://my.home-assistant.io/redirect/marketplace_repository/?owner=skabelkina&repository=ha-rtitek-r5m&category=integration)
[![Open your Home Assistant instance and start setting up a new integration.](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=rtitek_r5m)

</div>

---

Home Assistant integration for **Rti-Tek R5M** electric floor-heating thermostats over Modbus RTU (`9600` baud, `8N1`).

Requires Home Assistant 2026.11+.

> [!NOTE]
> This is an unofficial community integration and is not affiliated with or endorsed by Rti-Tek.

### Installation & Configuration

- **Marketplace / HACS**: click **Open Repository in Marketplace** above (or add `https://github.com/skabelkina/ha-rtitek-r5m`), install, and restart HA.
- **Manual**: copy `custom_components/rtitek_r5m` to `config/custom_components/rtitek_r5m` and restart HA.
- **Setup**: click **Add Integration** above (or add **Rti-Tek R5M** under **Devices & services**):
  - **Modbus RTU over TCP**: host, port (default `4002`), unit ID (`1–247`, default `1`).
  - **Serial port**: serial device, baud rate (default `9600`), unit ID (`1–247`, default `1`).
  - Update settings or switch connection type anytime via **Reconfigure**.

### Entities

All thermostat registers (`0x0000`–`0x0014`) are polled every 10 s in a single FC `0x03` read with 300 ms bus frame spacing.

#### Enabled by default
- **Climate**: HVAC mode (`off` / `heat` manual / `auto` weekly schedule), target temperature (`°C`, dynamic min/max & step), floor temperature, live action (`off` / `heating` / `idle`)
- **Sensors**: floor temperature (`°C`)
- **Binary sensors**: heating relay state, built-in sensor fault (`ER0`), floor sensor fault (`ER1`)
- **Configuration**: weekly schedule mode (`5+2` / `6+1` / `7` days), keypad lock (`unlocked` / `locked` / `remotely_locked`), sync time button

<details>
<summary><strong>Disabled by default</strong></summary>

- **Diagnostic sensors** (`°C`): minimum temperature limit, maximum temperature limit, frost protection temperature (`0` = off)

</details>

---

## Development

```bash
ruff check .
ruff format --check .
pytest --cov=custom_components.rtitek_r5m --cov-report=term-missing
```

---

Licensed under the [Apache License 2.0](LICENSE).
