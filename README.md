# GivEnergy Local

[![GitHub Release][releases-shield]][releases]
[![GitHub Activity][commits-shield]][commits]
[![License][license-shield]](LICENSE)
[![hacs][hacsbadge]][hacs]
[![Unit Tests][test-shield]][test-workflow]
[![Validation][validate-shield]][validate-workflow]
[![Pre-commit][pre-commit-shield]][pre-commit-workflow]
[![HA Compatibility][ha-compat-shield]][ha-compat-workflow]
[![Release Please][release-please-shield]][release-please-workflow]

This custom component provides local access to GivEnergy inverters via Modbus. This provides more frequent and reliable updates compared to using the GivEnergy Cloud API.

While the risk of something going wrong is low, bear in mind the use of this integration is entirely at your own risk.

## About this fork

This is a maintained fork of [cdpuk/givenergy-local][upstream]. It keeps the same integration (`givenergy_local`), so it replaces the upstream version in place, and it adds:

* **Battery pause:** the battery pause mode and pause slot controls can write to the inverter (HR318-320). Predbat's "freeze" uses this.
* **Charge and discharge slot 1 times:** separate start and end time entities for each slot.
* **Recovery from connection problems:** bounded connects and commands, reconnect backoff and a short recovery mode before entities go unavailable. See [Recovery mode](docs/troubleshooting.md#recovery-mode).
* **Inverter clock sensors:** the inverter's clock and how far it has drifted, as diagnostic sensors.
* **Lifetime battery totals:** how much energy has gone into and out of the battery. **Battery Charge Total** and **Battery Discharge Total** restart every 6,553.6 kWh. See [Lifetime battery totals](docs/energy-dashboard.md#lifetime-battery-totals).
* **Tolerance of bad slot values:** an out-of-range time slot register reads as unset instead of failing the whole refresh.
* **Current Home Assistant:** tested nightly against the latest release and the beta, while still supporting Home Assistant 2024.12 onwards.

It's tested on a third-generation hybrid inverter (firmware 316). Fixes from upstream are reviewed and ported as they appear; [UPSTREAM.md](UPSTREAM.md) records each decision.

## Compared with GivTCP

[GivTCP][givtcp] is the other main way to control GivEnergy equipment locally from Home Assistant, and both can be used with Predbat. Which suits you depends mostly on your hardware and how much you want to run.

**This integration is lighter.** It runs inside Home Assistant, like any other integration: there's no add-on or container, no MQTT broker and no extra ports. It's set up and reconfigured from Devices & Services, its entities belong to it directly, and it works on any Home Assistant installation from 2024.12 onwards, including Container and Core.

**GivTCP covers more.** It supports more equipment, including the Gateway, EMS, three-phase inverters, parallel All-in-Ones and the GivEnergy EV charger, which this integration either doesn't support or hasn't been tested with. It also offers MQTT, a REST API, InfluxDB output, a web dashboard and log viewer, and it's developed more actively, with frequent releases. In return it runs as a separate add-on or Docker container, and it needs an MQTT broker (usually the Mosquitto add-on) and the MQTT integration to get its data into Home Assistant.

As a rough guide:

* **Use this integration** with a single-phase inverter, if you want everything inside Home Assistant with as little to run as possible.
* **Use GivTCP** if you have a Gateway, EMS, three-phase system or EV charger, or you want MQTT, REST or InfluxDB.

Don't run both against the same inverter: polling it from two places causes errors (see [Troubleshooting](docs/troubleshooting.md)).

## Installation

This integration is delivered as a HACS custom repository.

1. Download and install [HACS][hacs-download].
2. Add a [custom repository][hacs-custom] in HACS. You will need to enter the URL of this repository when prompted: `https://github.com/davidnoyes/givenergy-local`.

If you already use the upstream integration, remove its custom repository from HACS before adding this one. Your configuration and entities carry over, because the integration's domain is unchanged.

## Configuration

You need to know the hostname or IP address of your inverter, which you can normally work out by looking at your router status pages. When using an IP address that was issued with DHCP, bear in mind it needs to remain stable; this is normally fine since inverters stay connected 24/7.

* Go to **Configuration** > **Devices & Services** > **Add Integration**, then find **GivEnergy Local** in the list.
* Enter the inverter address when prompted.

Your Home Assistant instance must be able to establish a TCP connection to your inverter on port 8899.

## Documentation

* [Energy dashboard](docs/energy-dashboard.md)
* [Inverter controls](docs/controls.md)
* [Troubleshooting](docs/troubleshooting.md)
* [Uploading to pvoutput.org](docs/pvoutput.md)

## Limitations

GivEnergy's hardware business has closed, so no new inverters or inverter firmware are expected. Behaviour that works on your firmware today should keep working. Models and firmware versions the maintainer hasn't seen may still behave differently, so check the integration with your own inverter before relying on it for automations.

If this happens, bear in mind the maintainers of this integration do not have access to your equipment, so debugging such issues can be challenging. Raise an issue with as much detail as possible to make it easier to help you.

## Acknowledgements

### givenergy_modbus

The Modbus protocol implementation for GivEnergy systems was originally created by the [`givenergy-modbus`][givenergy-modbus] project. Huge thanks goes to the author and contributors for unpicking the non-standard low level technical details of the protocol.

Since the project was paused, the current implementation of this integration uses an embedded forked version of the library so that further bugfixes and updates can be made without an external dependency.

### GivTCP

Several compatibility fixes made in [GivTCP][givtcp] have been reused here.

## Contributing

If you want to contribute to this please read the [Contribution Guidelines](CONTRIBUTING.md).

[commits-shield]: https://img.shields.io/github/commit-activity/y/davidnoyes/givenergy-local.svg?style=for-the-badge
[commits]: https://github.com/davidnoyes/givenergy-local/commits/master
[hacs]: https://github.com/custom-components/hacs
[hacsbadge]: https://img.shields.io/badge/HACS-Custom-orange.svg?style=for-the-badge
[license-shield]: https://img.shields.io/github/license/davidnoyes/givenergy-local.svg?style=for-the-badge
[releases-shield]: https://img.shields.io/github/release/davidnoyes/givenergy-local.svg?style=for-the-badge
[releases]: https://github.com/davidnoyes/givenergy-local/releases
[test-shield]: https://img.shields.io/github/actions/workflow/status/davidnoyes/givenergy-local/test.yaml?branch=master&style=for-the-badge&label=tests
[test-workflow]: https://github.com/davidnoyes/givenergy-local/actions/workflows/test.yaml
[validate-shield]: https://img.shields.io/github/actions/workflow/status/davidnoyes/givenergy-local/validate.yaml?branch=master&style=for-the-badge&label=validation
[validate-workflow]: https://github.com/davidnoyes/givenergy-local/actions/workflows/validate.yaml
[pre-commit-shield]: https://img.shields.io/github/actions/workflow/status/davidnoyes/givenergy-local/pre-commit.yaml?branch=master&style=for-the-badge&label=pre-commit
[pre-commit-workflow]: https://github.com/davidnoyes/givenergy-local/actions/workflows/pre-commit.yaml
[ha-compat-shield]: https://img.shields.io/github/actions/workflow/status/davidnoyes/givenergy-local/homeassistant-compatibility.yaml?branch=master&style=for-the-badge&label=ha%20compat
[ha-compat-workflow]: https://github.com/davidnoyes/givenergy-local/actions/workflows/homeassistant-compatibility.yaml
[release-please-shield]: https://img.shields.io/github/actions/workflow/status/davidnoyes/givenergy-local/release-please.yaml?branch=master&style=for-the-badge&label=release
[release-please-workflow]: https://github.com/davidnoyes/givenergy-local/actions/workflows/release-please.yaml
[upstream]: https://github.com/cdpuk/givenergy-local
[givenergy-modbus]: https://github.com/dewet22/givenergy-modbus
[givtcp]: https://github.com/britkat1980/giv_tcp
[hacs-download]: https://hacs.xyz/docs/setup/download
[hacs-custom]: https://hacs.xyz/docs/faq/custom_repositories
