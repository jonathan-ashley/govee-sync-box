"""Synthetic fixtures only: no captures or household keys."""
import asyncio
import importlib.machinery
import pathlib
import sys
import types
import unittest

# Load pure protocol and session modules without installing Home Assistant.
package = types.ModuleType("govee_sync_box")
package.__path__ = [str(pathlib.Path(__file__).resolve().parents[1] / "custom_components/govee_sync_box")]
package.__spec__ = importlib.machinery.ModuleSpec("govee_sync_box", None, is_package=True)
sys.modules["govee_sync_box"] = package
from govee_sync_box.protocol import (
    FrameCipher, frame, parse_status, signal_present, VENDOR_KEY,
    power_command, input_command, handshake_payload, Update, checksum,
)
from govee_sync_box.session import Session, SessionError
from govee_sync_box.policy import Policy, parse_ports


class ProtocolTests(unittest.TestCase):
    def test_frame_and_cipher(self):
        cipher = FrameCipher(bytes(range(16)))
        payload = bytes.fromhex("aa a9 03 02 01 f0")
        encoded = cipher.encode(payload)
        self.assertEqual(len(encoded), 20)
        self.assertEqual(cipher.decode(encoded), frame(payload))
        self.assertEqual(checksum(frame(payload)), 0)
        corrupted = encoded[:-1] + bytes([encoded[-1] ^ 1])
        with self.assertRaises(ValueError):
            cipher.decode(corrupted)
        with self.assertRaises(ValueError):
            cipher.decode(b"short")

    def test_aes_known_vector(self):
        key = bytes.fromhex("000102030405060708090a0b0c0d0e0f")
        plaintext = bytes.fromhex("00112233445566778899aabbccddeeff")
        cipher = FrameCipher(key)
        self.assertEqual(cipher.encode(plaintext)[:16].hex(),
                         "69c4e0d86a7b0430d8cdb78070b4c55a")

    def test_power(self):
        for raw, expected in [("aa 01 01", True), ("aa 01 00", False),
                              ("ee 30 01 0f", True), ("ee 30 01 00", False)]:
            self.assertEqual(parse_status(frame(bytes.fromhex(raw))), Update(power=expected))
        self.assertIsNone(parse_status(frame(bytes.fromhex("33 01 00"))))
        self.assertIsNone(parse_status(frame(bytes.fromhex("aa 01 02"))))
        self.assertEqual(power_command(True), b"\x33\x01\x01")

    def test_all_mask_combinations_and_ports(self):
        for nibble in range(16):
            for selected in range(1, 5):
                for prefix in (bytes.fromhex("aa a9 03"), bytes.fromhex("ee 30 03")):
                    update = parse_status(frame(prefix + bytes([2, selected, nibble << 4])))
                    self.assertEqual(update, Update(source=selected, mask=nibble << 4))
                    for port in range(1, 5):
                        self.assertEqual(signal_present(update.mask, port), bool(nibble & (8 >> (port-1))))
                self.assertEqual(input_command(selected), bytes([0x33, 0xa9, 3, 1, selected]))

    def test_reject_unknown_report(self):
        for value in ("aa a9 03", "aa a9 03 01 01 80", "aa a9 03 02 05 f0",
                      "ee 30 03 02 01 80 01", "33 a9 00"):
            self.assertIsNone(parse_status(frame(bytes.fromhex(value))))
        with self.assertRaises(ValueError):
            input_command(5)

    def test_handshake_random(self):
        self.assertEqual(len(handshake_payload(1)), 19)
        self.assertNotEqual(handshake_payload(1), handshake_payload(1))


class PolicyTests(unittest.TestCase):
    def test_disabled(self):
        self.assertIsNone(Policy().choose(0x80, 0xc0, 1, {}))

    def test_takeover(self):
        self.assertEqual(Policy(enabled=True).choose(0x80, 0xc0, 1, {2: 10}), 2)

    def test_return_and_fallback(self):
        p = Policy(enabled=True)
        self.assertEqual(p.choose(0xe0, 0xa0, 2, {1: 1, 3: 2}), 3)
        self.assertEqual(p.choose(0x40, 0, 2, {}), 1)

    def test_inactive_loss_no_change(self):
        self.assertIsNone(Policy(enabled=True).choose(0xc0, 0x80, 1, {}))

    def test_ignore_persistent_source(self):
        p = Policy(enabled=True, activation=(1,2,3), returns=(1,2,3))
        self.assertIsNone(p.choose(0x80, 0x90, 1, {}))
        self.assertEqual(p.choose(0x50, 0x10, 2, {}), 1)

    def test_priority(self):
        p = Policy(enabled=True, mode="priority", priority=(2, 3, 1, 4))
        self.assertEqual(p.choose(0x80, 0xc0, 1, {}), 2)
        self.assertIsNone(p.choose(0x40, 0xc0, 2, {}))

    def test_reconnect(self):
        p = Policy(enabled=True)
        self.assertIsNone(p.choose(0xc0, 0xc0, 1, {}, reconcile=True))
        self.assertEqual(p.choose(0x80, 0x80, 2, {}, reconcile=True), 1)

    def test_port_validation(self):
        self.assertEqual(parse_ports(""), ())
        self.assertEqual(parse_ports("4, 2, 3, 1", all_ports=True), (4, 2, 3, 1))
        for value in ("1,1", "5", "abc"):
            with self.assertRaises(ValueError):
                parse_ports(value)


class FakeBox:
    """Independent synthetic BLE peer with immediate responses and push duplicates."""
    def __init__(self):
        self.cipher = FrameCipher(VENDOR_KEY)
        self.session_key = bytes(range(16))
        self.callback = None
        self.power = False
        self.port = 1
        self.mask = 0x90
        self.reject = False

    async def start_notify(self, uuid, callback):
        self.callback = callback

    def notify(self, payload):
        self.callback(None, self.cipher.encode(payload))

    async def write_gatt_char(self, uuid, raw, response=False):
        data = self.cipher.decode(raw)
        if data[:2] == b"\xe7\x01":
            self.notify(b"\xe7\x01" + self.session_key)
        elif data[:2] == b"\xe7\x02":
            self.notify(b"\xe7\x02")
            self.cipher = FrameCipher(self.session_key)
            self.notify(bytes([0xee, 0x30, 3, 2, self.port, self.mask]))
        elif data[:2] == b"\xaa\x01":
            self.notify(bytes([0xaa, 1, int(self.power)]))
        elif data[:3] == b"\xaa\xa9\x03":
            self.notify(bytes([0xaa, 0xa9, 3, 2, self.port, self.mask]))
        elif data[:2] == b"\x33\x01":
            self.power = bool(data[2])
            self.notify(bytes([0x33, 1, int(self.reject)]))
            self.notify(bytes([0xee, 0x30, 1, 0x0f if self.power else 0]))
        elif data[:3] == b"\x33\xa9\x03":
            self.port = data[4]
            self.notify(bytes([0x33, 0xa9, int(self.reject)]))
            self.notify(bytes([0xee, 0x30, 3, 2, self.port, self.mask]))
        elif data[:2] == b"\xaa\x00":
            self.notify(b"\xaa\x00")


class SessionTests(unittest.IsolatedAsyncioTestCase):
    async def test_full_session(self):
        updates = []
        box = FakeBox()
        session = Session(box, updates.append)
        await session.establish()
        self.assertEqual(updates[-1], Update(source=1, mask=0x90))
        self.assertFalse(await session.read_power())
        await session.set_power(True)
        self.assertEqual(updates[-1], Update(power=True))
        await session.set_source(4)
        self.assertEqual(updates[-1], Update(source=4, mask=0x90))
        await session.heartbeat()
        box.notify(bytes.fromhex("ee 30 03 02 04 f0"))
        self.assertEqual(updates[-1], Update(source=4, mask=0xf0))

    async def test_rejected_command(self):
        box = FakeBox()
        session = Session(box, lambda update: None)
        await session.establish()
        box.reject = True
        with self.assertRaises(SessionError):
            await session.set_power(True)

    async def test_disconnect_fails_pending(self):
        box = FakeBox()
        session = Session(box, lambda update: None)
        await session.establish()
        async def no_response(*args, **kwargs):
            session.disconnected()
        box.write_gatt_char = no_response
        with self.assertRaises(SessionError):
            await session.read_power()


# Exercise the actual controller with only the HA/BLE boundary stubbed. The
# test suite remains runnable without installing Home Assistant Core.
from unittest.mock import patch, AsyncMock


def _stub_module(name, **attributes):
    module = types.ModuleType(name)
    module.__dict__.update(attributes)
    return module


with patch.dict(sys.modules, {
    "bleak": _stub_module("bleak"),
    "bleak.exc": _stub_module("bleak.exc", BleakError=type("BleakError", (Exception,), {})),
    "bleak_retry_connector": _stub_module(
        "bleak_retry_connector", BleakClientWithServiceCache=object,
        establish_connection=AsyncMock()),
    "homeassistant": _stub_module("homeassistant"),
    "homeassistant.components": _stub_module("homeassistant.components", bluetooth=object()),
    "homeassistant.config_entries": _stub_module("homeassistant.config_entries", ConfigEntry=object),
    "homeassistant.core": _stub_module("homeassistant.core", HomeAssistant=object, callback=lambda fn: fn),
    "homeassistant.exceptions": _stub_module(
        "homeassistant.exceptions", HomeAssistantError=type("HomeAssistantError", (Exception,), {})),
}):
    from govee_sync_box.controller import Controller


class ControllerTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        entry = types.SimpleNamespace(
            data={"address": "synthetic"},
            options={"auto": True, "gain_delay": 0, "loss_delay": 0},
            async_create_background_task=lambda hass, coro, name: asyncio.create_task(coro),
        )
        self.controller = c = Controller(None, entry)
        c.available = True
        c.power = False
        c.source = 1
        c.mask = c._stable = 0x80
        async def set_source(port):
            c._report(Update(source=port, mask=c.mask))
        async def set_power(on):
            c._report(Update(power=on))
        c._session = types.SimpleNamespace(
            set_source=AsyncMock(side_effect=set_source),
            set_power=AsyncMock(side_effect=set_power),
        )

    async def asyncTearDown(self):
        await self.controller.stop()

    async def settle(self):
        # Drain zero-delay debounce callbacks and the queued selection task.
        await asyncio.sleep(0)
        await asyncio.sleep(0)
        if self.controller._auto_task is not None:
            await self.controller._auto_task

    async def test_gain_and_loss_while_off(self):
        c = self.controller
        c._report(Update(source=1, mask=0xc0))
        await self.settle()
        self.assertEqual(c.source, 2)
        c._report(Update(source=2, mask=0x80))
        await self.settle()
        self.assertEqual(c.source, 1)
        self.assertFalse(c.power)
        c._session.set_power.assert_not_awaited()
        self.assertEqual(c._session.set_source.await_count, 2)

    async def test_external_power_changes_preserve_debounce(self):
        c = self.controller
        c._report(Update(mask=0xc0))
        c._report(Update(power=True))
        c._report(Update(power=False))
        await self.settle()
        self.assertEqual(c.source, 2)
        self.assertFalse(c.power)

    async def test_power_command_preserves_debounce(self):
        c = self.controller
        c.power = True
        c._report(Update(mask=0xc0))
        await c.set_power(False)
        await self.settle()
        self.assertEqual(c.source, 2)
        self.assertFalse(c.power)
        c._session.set_power.assert_awaited_once_with(False)

    async def test_reconcile_while_off(self):
        c = self.controller
        c.source = 2
        c._reconcile()
        await self.settle()
        self.assertEqual(c.source, 1)
        c._session.set_power.assert_not_awaited()

    async def test_reconcile_retains_active_source(self):
        c = self.controller
        c.mask = c._stable = 0xc0
        c._reconcile()
        await self.settle()
        self.assertEqual(c.source, 1)
        c._session.set_source.assert_not_awaited()

    async def test_disabled_while_off(self):
        c = self.controller
        c.policy = Policy(enabled=False)
        c._report(Update(mask=0xc0))
        await self.settle()
        c._session.set_source.assert_not_awaited()

    async def test_manual_selection_cancels_pending_auto(self):
        c = self.controller
        c._report(Update(mask=0xc0))
        await c.set_source(4)
        await self.settle()
        self.assertEqual(c.source, 4)
        c._session.set_source.assert_awaited_once_with(4)

    async def test_disconnect_cancels_pending_auto(self):
        c = self.controller
        c._report(Update(mask=0xc0))
        c._invalidate()
        await self.settle()
        c._session.set_source.assert_not_awaited()
