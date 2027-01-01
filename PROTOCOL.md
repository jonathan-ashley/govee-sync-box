# H6604 protocol notes

Verified on firmware 1.01.02. All frames are 20 bytes. Payloads are padded to 19 bytes; byte 19 is XOR of bytes 0–18. First 16 bytes AES-128 ECB; last four bytes RC4 restarted per frame. The fixed vendor protocol key is public; the negotiated key is private to the connection.

- Subscribe to characteristic `00010203-0405-0607-0809-0a0b0c0d2b10`.
- Write without response to `00010203-0405-0607-0809-0a0b0c0d2b11`.
- Request E7 01 and E7 02, each with 17 random bytes, encrypted using vendor key. First reply bytes 2–17 provide session key; second reply confirms using vendor key, then switch cipher.
- Keepalive AA 00, echoed; observed cadence 3 seconds.

| Operation | Payload | Response |
|---|---|---|
| Read power | AA 01 | AA 01 00/01 |
| Set power | 33 01 00/01 | 33 01 00 (ACK); EE 30 01 00/0F (push) |
| Read input | AA A9 03 | AA A9 03 02 PORT MASK |
| Select input | 33 A9 03 01 PORT | 33 A9 00 (ACK) |
| Unsolicited input/signal change | — | EE 30 03 02 PORT MASK |

PORT is 1–4. MASK high bits are HDMI1=80, HDMI2=40, HDMI3=20, HDMI4=10, all hexadecimal. Signal notifications are often duplicated; state changes are deduplicated. Acknowledgement is not confirmation of selected input: hardware typically takes ~1.5 seconds, and re-selecting the same input may not generate a push.

Reference: [govee-homeassistant PR #373](https://github.com/lasswellt/govee-homeassistant/pull/373) describes selected-source signal readback; independent capture analysis established all four mask bits. [Reference crypto implementation](https://github.com/lasswellt/govee-homeassistant/blob/ee62f2bebdedc8437be49b7c83c540842755f117/custom_components/govee/api/ble_crypto_v1.py), attributed to Brady Woods (MIT). No capture data or session keys are included.
