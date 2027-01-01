# Changelog

## 0.2.1 — 2027-01-01

- Fix automatic HDMI switching when the Sync Box reports lighting power off.
- Preserve pending signal debounce across lighting power changes; do not send power commands during automatic switching.
- Apply normal source reconciliation after reconnect regardless of lighting state.
- Add controller-level regression tests. Real HDMI signal notification while off is confirmed; physical off-state source switching still needs acceptance testing.

## 0.2.0 — 2027-01-01

First versioned, hardware-tested early release of Govee Sync Box.

- Local Bluetooth power and confirmed HDMI source control for H6604.
- Four HDMI signal sensors and configurable automatic switching.
- Verified with real PlayStation 5 and Nintendo Switch wake/sleep tests, and alongside Matter.
- Bundled original integration icon for Home Assistant and Marketplace.
- Updated installation, troubleshooting and hardware acceptance documentation, including confirmed Bluetooth exclusivity with app Wi-Fi control still available.

Long-term reliability, other hardware/firmware and all HDMI renegotiation edge cases remain unverified.
