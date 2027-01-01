# Govee Sync Box

Local Bluetooth integration for Home Assistant. Intended for Govee AI Sync Box 2 H6604. Not affiliated with Govee.

**Early release (0.2.1):** Tested on real H6604 hardware and Home Assistant 2026.12. Power, all four inputs, signal sensors, automatic switching with PlayStation 5 and Nintendo Switch, integration reload and Matter coexistence have been verified. Longer-term stability and additional firmware versions remain unverified.

## Features

- Native media player: confirmed power and HDMI 1–4 source control.
- Four HDMI signal binary sensors, updated from the box's notifications.
- Optional automatic switching with configurable activation and return ports, priority, fallback and signal gain/loss debounce.
- Persistent active BLE connection via Home Assistant's Bluetooth integration, including compatible active Bluetooth proxies.
- No cloud account or API key.

## Install

In Home Assistant Marketplace, add this repository (Integration), install and restart Home Assistant. For older HACS installations use the custom repository option (Integration); the minimum supported Home Assistant version is 2026.12.0. Alternatively copy only `custom_components/govee_sync_box` into the Home Assistant configuration directory's `custom_components`. In Settings → Devices & Services, accept discovery or add Govee Sync Box. An active, connectable Bluetooth adapter or proxy must be in range. Do not run a competing BLE integration against the same device. If the box is not discovered or will not connect, fully close the Govee Home app on nearby phones/tablets and retry. On the tested H6604, the Govee Home app cannot connect via Bluetooth while this integration holds its active connection. App control over Wi-Fi continues to work when the box is connected to Wi-Fi.

Set HDMI input names in Configure. Automatic switching is disabled by default; enable using the configuration switch or options. Configure comma-separated port numbers independently for activation (new signal takes over) and return eligibility (active alternative when the selected source loses signal). Priority must include all four ports. Recent mode prefers a newly active input and then the most recently activated still eligible input, using priority as a tie breaker. Priority mode protects a higher-priority active source. Fallback is selected when no eligible source has signal. Keep devices that transmit in standby out of the activation and/or return lists as appropriate.

Manual input changes cancel pending automatic switches; automatic operation resumes with subsequent stable signal changes. Automatic HDMI switching is independent of the reported lighting power state, including when the box reports off; switching never sends lighting power commands. It requires an available Bluetooth connection and HDMI status. On reconnection, fresh state is read; an active selected source is retained, otherwise the policy reconciles to an eligible input or fallback. If Bluetooth is unavailable, state is unavailable, not assumed off.

## Supported hardware

| Model | Firmware | Status |
| --- | --- | --- |
| H6604 | 1.01.02 | Power, four inputs and four signal bits verified; automatic switching and Matter coexistence tested |

Other models are not supported yet. Actual video signal presence is not necessarily the same as source-device power or sleep. Some HDMI sources maintain signal in standby. A PlayStation 5 can keep transmitting for several seconds after entering Rest Mode, whereas a Nintendo Switch may lose signal much sooner. The configured debounce is measured from signal change, not the source device’s sleep command. Start with 3 seconds on gain and 8 seconds on loss; decrease loss to 3 seconds if your hardware is reliable, but allow for brief HDR and refresh-rate renegotiations. The official app uses a three-second encrypted heartbeat; this implementation initially retains that cadence for link maintenance, not status polling. Longer safe intervals need testing. Bluetooth exclusivity and simultaneous Govee app Wi-Fi control were confirmed on the tested H6604. A persistent active connection consumes a proxy connection slot and may prevent other clients connecting.

## Protocol and attribution

See [protocol notes](PROTOCOL.md). The vendor's fixed-key AES/RC4 protocol is legacy and not authenticated; it is not a substitute for secure transport. No raw captures, personal addresses, or negotiated session keys are published or logged. Thanks to Brady Woods (govee-ble-local) and the govee-homeassistant contributors, including kadingb, for independent protocol research and reference implementation.

## Development

Run `python -m unittest discover -s tests -v` from the repository root after installing cryptography. See [hardware acceptance checklist](TESTING.md). Installable as a custom Marketplace repository; inclusion in the default Marketplace catalogue is not claimed.
