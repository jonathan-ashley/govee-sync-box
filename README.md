# Govee Sync Box

Experimental local Bluetooth integration for Home Assistant. Intended for Govee AI Sync Box 2 H6604. Not affiliated with Govee.

**Pre-release:** Protocol verified from H6604 hardware captures; this implementation has not yet been tested on a running Home Assistant instance or with a physical device. Keep existing controls until acceptance testing is complete.

## Features

- Native media player: confirmed power and HDMI 1–4 source control.
- Four HDMI signal binary sensors, updated from the box's notifications.
- Optional automatic switching with configurable activation and return ports, priority, fallback and signal gain/loss debounce.
- Persistent active BLE connection via Home Assistant's Bluetooth integration, including compatible active Bluetooth proxies.
- No cloud account or API key.

## Install (after repository publication)

In HACS, add this repository as a custom repository (Integration), install and restart Home Assistant. Alternatively copy only `custom_components/govee_sync_box` into the Home Assistant configuration directory's `custom_components`. In Settings → Devices & Services, accept discovery or add Govee Sync Box. An active, connectable Bluetooth adapter or proxy must be in range. Do not run a competing BLE integration against the same device.

Set HDMI input names in Configure. Automatic switching is disabled by default; enable using the configuration switch or options. Configure comma-separated port numbers independently for activation (new signal takes over) and return eligibility (active alternative when the selected source loses signal). Priority must include all four ports. Recent mode prefers a newly active input and then the most recently activated still eligible input, using priority as a tie breaker. Priority mode protects a higher-priority active source. Fallback is selected when no eligible source has signal. Keep devices that transmit in standby out of the activation and/or return lists as appropriate.

Manual input changes cancel pending automatic switches; automatic operation resumes with subsequent stable signal changes. Automatic switching never turns the box on or off. On reconnection, fresh state is read; an active selected source is retained, otherwise the policy reconciles to an eligible input or fallback. If Bluetooth is unavailable, state is unavailable, not assumed off.

## Supported hardware

| Model | Firmware | Status |
| --- | --- | --- |
| H6604 | 1.01.02 | Power, source, all signal bits verified from Bluetooth capture; integration hardware acceptance pending |

Other models are not supported yet. Actual video signal presence is not necessarily the same as source-device power or sleep. Some HDMI sources maintain signal in standby. The official app uses a three-second encrypted heartbeat; this implementation initially retains that cadence for link maintenance, not status polling. Longer safe intervals and app coexistence need testing. A persistent active connection consumes a proxy connection slot and may prevent other clients connecting.

## Protocol and attribution

See [protocol notes](PROTOCOL.md). The vendor's fixed-key AES/RC4 protocol is legacy and not authenticated; it is not a substitute for secure transport. No raw captures, personal addresses, or negotiated session keys are published or logged. Thanks to Brady Woods (govee-ble-local) and the govee-homeassistant contributors, including kadingb, for independent protocol research and reference implementation.

## Development

Run `python -m unittest discover -s tests -v` from the repository root after installing cryptography. See [hardware acceptance checklist](TESTING.md). HACS custom repository compatibility is intended; inclusion in the default HACS catalogue is not claimed.
