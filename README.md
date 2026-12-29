# Shark Local Home Assistant Integration

<!-- [![Open your Home Assistant instance and show the add integration dialog with a specific integration pre-selected.](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start?domain=shark_local) -->

[![Open your Home Assistant instance and open a repository in the Marketplace.](https://my.home-assistant.io/badges/marketplace_repository.svg)](https://my.home-assistant.io/redirect/marketplace_repository/?category=integration&repository=ha-sharklocal&owner=sharkiqlibs)

Shark Local is a local-only Home Assistant custom integration for supported Shark
robot vacuums. It uses [`sharklocal`](https://github.com/sharkiqlibs/sharklocal)
for all device communication.

## Compatibility

Compatibility is limited to models listed in the `sharklocal` compatibility matrix:

<https://github.com/sharkiqlibs/sharklocal/blob/main/docs/compatibility.md>

## Setup notes

- Configure one Shark Local config entry per vacuum.
- Use a local host/IP address reachable from Home Assistant (for example, `192.168.1.50` or `vacuum-example.local`).
- Shark Local can use REST and/or MQTT transports through `sharklocal`.
- The integration polls status and subscribes to MQTT status updates when available.

## Entities and behavior

- Native vacuum entity with start, pause, and return-home commands.
- Battery, charging, cleaning, and detailed mode entities.
- Diagnostic Wi-Fi entities are disabled by default.
- Optional explore button and event entity are exposed only when supported by the selected mapping.

## Re-probe

You can re-probe mapping support after updates with:

- the `shark_local.reprobe` action,
- the per-device **Re-probe** diagnostic button,
- reconfigure flow (optional probe on save).

## Known limitations

- Firmware upgrades are not reported or performed.
- Not all models can be controlled locally, and firmware updates can break local control at any time. We cannot recommend making purchase decisions based off of the state of this project.

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md) for development setup, style, testing,
and linting instructions.
