# Hardware acceptance checklist

1. Install in HA alongside existing Matter controls without changing automations. Confirm discovery, connection and all entities.
2. Test available/unavailable and off/on; compare with device/app. Check the Matter light reports corresponding state, including changes originating in Matter.
3. Select each of four inputs, repeat the same input, change using physical/Govee controls, verify actual source and signal sensors. Check commands while power is off separately.
4. Test each source wake, sleep, disconnect and reconnect while another input is selected. Signal and source should update without polling. Exercise HDR/refresh rate transitions.
5. Configure labels, activation and return eligibility, fallback and delays. Enable auto switching; verify new sources, loss, fallback, priority, manual override and no unexpected switching when automatic switching is disabled; verify switching while the lighting power is off. Test simultaneous and short-lived events.
6. Restart HA/reload integration, interrupt Bluetooth, disconnect and reconnect proxy. State should become unavailable and recover without treating already-active inputs as new activations.
7. Verify app coexistence (single connection limitations), active proxy connection slot use, heartbeat cadence and stability over extended viewing.
8. After successful acceptance only, migrate existing automations from the notification workaround and verify dependencies. Keep Matter until its separate lighting functionality is reviewed.

## H6604 acceptance results — 2027-01-01

- Passed on Home Assistant 2026.12.4: discovery (after closing phone app), BLE power, confirmed selection of all four ports, four signal sensors, Matter power synchronisation both directions, integration reload and automatic switching persistence.
- Passed: automatic wake and return behaviour with PlayStation 5 and Nintendo Switch. PS5 continued transmitting after Rest Mode; loss debounce tuned to 3 seconds for this installation.
- Pending: extended normal use, HDR/refresh-rate renegotiation, forced proxy interruption, manual override and priority edge cases on hardware, standby behaviour of continuously signalling sources.
- Confirmed: Govee Home app Bluetooth control is unavailable while the integration holds the connection; app Wi-Fi control remains functional.

## 0.2.1 regression checks

- Recorded real HDMI 2 signal gain while the lighting state was off.
- Simulated controller tests cover signal gain/loss, power changes during debounce, manual selection, disabled switching and reconnect with lighting off. Physical source-command confirmation with lighting off remains to be tested.
