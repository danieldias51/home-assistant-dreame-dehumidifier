# Dreame Dehumidifier for Home Assistant

[![hacs_badge](https://img.shields.io/badge/HACS-Custom-41BDF5.svg)](https://github.com/hacs/integration)

Standalone Home Assistant custom integration for **Dreame Smart Dehumidifiers** (tested on **Dreame DD20** / `dreame.dehum.u2512`) using the DreameHome cloud RPC and real-time MQTT push protocol.

No `token` extraction or `dreame_vacuum` dependency is required.

## Features

- **Humidifier entity**: Power on/off, target humidity (`30–80%`), operating modes (`Auto`, `Sleep`, `Clothes Dry`, `Custom`), and live action (`drying`, `idle`, `off`).
- **Sensors**: Current humidity (`%`), ambient temperature (`°C`), operating state (`working`, `standby`, `preheating`, `air_drying`), air dry remaining (`s`), timer remaining (`h`), and fault code.
- **Binary sensors**: Water tank full, preheating, air drying active, and fault indicator.
- **Fan speed (`select`)**: `Low` / `High`.
- **Switches**: Swing, Child Lock, Plasma Purification, Auto Dry After Shutdown, Air Drying (starts air dry maintenance or stops active post-shutdown/maintenance air drying), and Keypress Tone.
- **Number**: Off timer (`0–24` hours; `0` disables).
- **Real-time updates**: Subscribes to DreameHome MQTT `properties_changed` and `event_occured` pushes with periodic cloud polling fallback.

## Installation

### Via HACS (Custom Repository)

1. Open **HACS** → **Integrations** → **⋮** (top right) → **Custom repositories**.
2. Add this repository URL with category **Integration**.
3. Search for **Dreame Dehumidifier**, click **Download**, and restart Home Assistant.

### Manual Installation

Copy `custom_components/dreame_dehumidifier` into your Home Assistant `/config/custom_components/` directory and restart Home Assistant.

## Configuration

1. Go to **Settings** → **Devices & Services** → **Add Integration**.
2. Search for **Dreame Dehumidifier**.
3. Enter your **DreameHome** email/username, password, region (`eu`, `us`, `cn`, `sg`, `ru`, `kr`), and app account (`dreame`).

## Credits

The DreameHome cloud and MQTT protocol client in `cloud.py` is adapted from [Tasshack/dreame-vacuum](https://github.com/Tasshack/dreame-vacuum) (MIT License).
